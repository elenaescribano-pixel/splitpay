
targetScope = 'resourceGroup'

// Deploy only inside the selected resource group.
param location string = 'westeurope'

// Unique, lowercase registry name.
var registryName = 'smdg1${uniqueString(resourceGroup().id)}'
var environmentName = 'smd-g1-env'

// Stores the Docker images for SplitPay.
resource registry 'Microsoft.ContainerRegistry/registries@2025-11-01' = {
  name: registryName
  location: location
  sku: {
    name: 'Basic'
  }
  properties: {
    adminUserEnabled: false
    publicNetworkAccess: 'Enabled'
  }
  tags: {
    project: 'splitpay'
    team: 'g1'
  }
}

// Hosts the frontend and backend Container Apps.
// Applications and PostgreSQL are added in later stages.
resource containerEnvironment 'Microsoft.App/managedEnvironments@2026-01-01' = {
  name: environmentName
  location: location
  properties: {
    zoneRedundant: false
  }
  tags: {
    project: 'splitpay'
    team: 'g1'
  }
}

output registryName string = registry.name
output registryLoginServer string = registry.properties.loginServer
output environmentName string = containerEnvironment.name
