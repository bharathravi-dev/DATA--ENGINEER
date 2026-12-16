// FoodRun storage + Event Hubs as code. NOT RUN here.
// az deployment group create -g rg-foodrun-sandbox -f main.bicep -p suffix=1234
param location string = resourceGroup().location
param suffix string

resource lake 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: 'stfoodrun${suffix}'
  location: location
  sku: { name: 'Standard_LRS' }
  kind: 'StorageV2'
  properties: {
    isHnsEnabled: true
    allowBlobPublicAccess: false
    allowSharedKeyAccess: false
    minimumTlsVersion: 'TLS1_2'
  }
}

resource ehns 'Microsoft.EventHub/namespaces@2024-01-01' = {
  name: 'evhns-foodrun-${suffix}'
  location: location
  sku: { name: 'Standard', tier: 'Standard', capacity: 1 }
}

resource orders 'Microsoft.EventHub/namespaces/eventhubs@2024-01-01' = {
  parent: ehns
  name: 'orders'
  properties: { partitionCount: 4, messageRetentionInDays: 3 }
}

resource cgLake 'Microsoft.EventHub/namespaces/eventhubs/consumergroups@2024-01-01' = {
  parent: orders
  name: 'lakehouse'
}

output lakeName string = lake.name
