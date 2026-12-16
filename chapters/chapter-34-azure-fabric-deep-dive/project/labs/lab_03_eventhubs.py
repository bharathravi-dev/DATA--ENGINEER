"""Lab 03: Azure Event Hubs on the official emulator.

1. Send one day of orders with partition_key = city: each city lands on one partition,
   in order (4 partitions, set in infra/eventhubs_config.json)
2. Two consumer groups (lakehouse, realtime) read the same events independently
3. Checkpointing to Blob storage: a consumer processes part of the stream, saves its
   position, "crashes", and a new consumer resumes from the checkpoint
"""
from __future__ import annotations

import asyncio
import json
import sys
import uuid
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from azure.eventhub import EventData  # noqa: E402
from azure.eventhub.aio import EventHubConsumerClient, EventHubProducerClient  # noqa: E402
from azure.eventhub.extensions.checkpointstoreblobaio import BlobCheckpointStore  # noqa: E402
from azure.storage.blob.aio import BlobServiceClient  # noqa: E402

from common import AZURITE, EVENTHUBS, ist_date, make_orders  # noqa: E402

HUB = "orders"


async def positions() -> dict[str, int]:
    prod = EventHubProducerClient.from_connection_string(EVENTHUBS, eventhub_name=HUB)
    async with prod:
        out = {}
        for p in await prod.get_partition_ids():
            props = await prod.get_partition_properties(p)
            out[p] = props["last_enqueued_sequence_number"]
        return out


async def send(orders) -> None:
    prod = EventHubProducerClient.from_connection_string(EVENTHUBS, eventhub_name=HUB)
    async with prod:
        by_city = defaultdict(list)
        for o in orders:
            by_city[o["city"]].append(o)
        for city, rows in by_city.items():
            batch = await prod.create_batch(partition_key=city)
            for o in rows:
                ev = EventData(json.dumps(o))
                ev.properties = {"run": RUN}
                try:
                    batch.add(ev)
                except ValueError:                      # batch full: send and start a new one
                    await prod.send_batch(batch)
                    batch = await prod.create_batch(partition_key=city)
                    batch.add(ev)
            await prod.send_batch(batch)


async def read(group: str, start: dict[str, int], seconds: float = 6, store=None, stop_after: int | None = None):
    """Read this run's events. With a checkpoint store, checkpoint after each event; stop_after simulates a crash."""
    client = EventHubConsumerClient.from_connection_string(EVENTHUBS, consumer_group=group, eventhub_name=HUB,
                                                           checkpoint_store=store)
    got = []

    async def on_event(pc, ev):
        if ev is None or (ev.properties or {}).get(b"run", b"").decode() != RUN:
            return
        if stop_after is not None and len(got) >= stop_after:
            return
        o = json.loads(ev.body_as_str())
        got.append((pc.partition_id, o["city"], o["order_id"], ev.sequence_number))
        if store is not None:
            await pc.update_checkpoint(ev)

    start_pos = {p: s for p, s in start.items()}     # exclusive: events after this sequence number
    async with client:
        task = asyncio.create_task(client.receive(on_event=on_event, starting_position=start_pos,
                                                  starting_position_inclusive=False, max_wait_time=2))
        await asyncio.sleep(seconds)
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
    return got


async def amain() -> dict:
    orders = [o for o in make_orders(days=1)]
    start = await positions()
    await send(orders)
    print(f"1) sent {len(orders)} orders for {ist_date(orders[0]['placed_at'])} with partition_key = city")

    lake = await read("lakehouse", start)
    rt = await read("realtime", start)
    part_of = defaultdict(set)
    for p, city, _, _ in lake:
        part_of[city].add(p)
    for city in sorted(part_of):
        ids = [oid for _, c, oid, _ in lake if c == city]
        sent = [o["order_id"] for o in orders if o["city"] == city]
        print(f"   {city:10s} -> partition {','.join(sorted(part_of[city]))}  {len(ids):3d} events, in send order: {ids == sent}")
    print(f"2) consumer group 'lakehouse' read {len(lake)}, 'realtime' read {len(rt)}: independent cursors")

    blob = BlobServiceClient.from_connection_string(AZURITE)
    container = f"checkpoints-{RUN}"
    async with blob:
        await blob.create_container(container)
    store = BlobCheckpointStore.from_connection_string(AZURITE, container)
    first = await read("lakehouse", start, store=store, stop_after=60)
    print(f"3) consumer A processed {len(first)} events, checkpointing each one, then crashed")
    # a new consumer with the same store: no explicit start position -> resumes from the checkpoints
    client_start = {p: "@latest" for p in start}           # used only for partitions without a checkpoint
    resumed = await read_from_checkpoint(store, client_start)
    overlap = {r[2] for r in first} & {r[2] for r in resumed}
    print(f"   consumer B resumed from the checkpoints: {len(resumed)} more events, overlap with A: {len(overlap)}; "
          f"total {len(first) + len(resumed)} of {len(orders)}")
    await store.close()
    return {"sent": len(orders), "lake": len(lake), "rt": len(rt), "one_partition_per_city": all(len(v) == 1 for v in part_of.values()),
            "first": len(first), "resumed": len(resumed), "overlap": len(overlap)}


async def read_from_checkpoint(store, fallback):
    client = EventHubConsumerClient.from_connection_string(EVENTHUBS, consumer_group="lakehouse", eventhub_name=HUB,
                                                           checkpoint_store=store)
    got = []

    async def on_event(pc, ev):
        if ev is None or (ev.properties or {}).get(b"run", b"").decode() != RUN:
            return
        got.append((pc.partition_id, None, json.loads(ev.body_as_str())["order_id"], ev.sequence_number))
        await pc.update_checkpoint(ev)

    async with client:
        task = asyncio.create_task(client.receive(on_event=on_event, starting_position=fallback, max_wait_time=2))
        await asyncio.sleep(8)
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
    return got


RUN = uuid.uuid4().hex[:8]


def main() -> dict:
    return asyncio.run(amain())


if __name__ == "__main__":
    main()
