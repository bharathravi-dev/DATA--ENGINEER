#!/usr/bin/env bash
# NOT RUN here. Creates a Managed Service for Apache Flink application for aws_msf/app.py.
# Prereqs: an MSK cluster with IAM auth, the two topics, an S3 bucket, an IAM role the service can assume
# with access to the bucket, MSK and CloudWatch Logs. Connector jars go in lib/ inside the zip.
set -euo pipefail
: "${BUCKET:?}" "${ROLE_ARN:?}" "${MSK_BOOTSTRAP:?}" "${SUBNETS:?comma-separated}" "${SG:?}"
APP=foodrun-city-revenue
mkdir -p build/lib && cp app.py build/
curl -sfL -o build/lib/flink-sql-connector-kafka.jar \
  https://repo1.maven.org/maven2/org/apache/flink/flink-sql-connector-kafka/5.1.0-2.2/flink-sql-connector-kafka-5.1.0-2.2.jar
curl -sfL -o build/lib/aws-msk-iam-auth.jar \
  https://repo1.maven.org/maven2/software/amazon/msk/aws-msk-iam-auth/2.3.2/aws-msk-iam-auth-2.3.2-all.jar
(cd build && zip -qr ../app.zip .)
aws s3 cp app.zip "s3://$BUCKET/flink/$APP.zip"

aws kinesisanalyticsv2 create-application --application-name "$APP" \
  --runtime-environment FLINK-2_2 --service-execution-role "$ROLE_ARN" \
  --application-configuration "{
    \"ApplicationCodeConfiguration\": {\"CodeContent\": {\"S3ContentLocation\": {
        \"BucketARN\": \"arn:aws:s3:::$BUCKET\", \"FileKey\": \"flink/$APP.zip\"}}, \"CodeContentType\": \"ZIPFILE\"},
    \"EnvironmentProperties\": {\"PropertyGroups\": [
      {\"PropertyGroupId\": \"kinesis.analytics.flink.run.options\",
       \"PropertyMap\": {\"python\": \"app.py\", \"jarfile\": \"lib/flink-sql-connector-kafka.jar\"}},
      {\"PropertyGroupId\": \"FoodRun\",
       \"PropertyMap\": {\"bootstrap\": \"$MSK_BOOTSTRAP\", \"in\": \"foodrun.order_events\", \"out\": \"foodrun.city_revenue_5min\"}}]},
    \"FlinkApplicationConfiguration\": {
      \"CheckpointConfiguration\": {\"ConfigurationType\": \"CUSTOM\", \"CheckpointingEnabled\": true, \"CheckpointInterval\": 60000},
      \"ParallelismConfiguration\": {\"ConfigurationType\": \"CUSTOM\", \"Parallelism\": 2, \"ParallelismPerKPU\": 1, \"AutoScalingEnabled\": true}},
    \"ApplicationSnapshotConfiguration\": {\"SnapshotsEnabled\": true},
    \"VpcConfigurations\": [{\"SubnetIds\": [\"${SUBNETS//,/\",\"}\"], \"SecurityGroupIds\": [\"$SG\"]}]
  }"
aws kinesisanalyticsv2 start-application --application-name "$APP" \
  --run-configuration '{"ApplicationRestoreConfiguration": {"ApplicationRestoreType": "RESTORE_FROM_LATEST_SNAPSHOT"}}'
echo "Billing is per KPU-hour (1 vCPU + 4 GB) plus 1 KPU per application for orchestration; stop it when done:"
echo "aws kinesisanalyticsv2 stop-application --application-name $APP"
