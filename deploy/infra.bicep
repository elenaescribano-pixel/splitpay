targetScope = 'resourceGroup'

// Azure region.
param location string = 'westeurope'

// Unique registry name and Container Apps environment.
var registryName = 'smdg1${uniqueString(resourceGroup().id)}'
var environmentName = 'smd-g1-env'

// Basic Container Registry for SplitPay Docker images.
resource registry 'Microsoft.ContainerRegistry/registries@2025-11-01' = {
  name: registryName
  location: location
  sku: {
    name: 'Basic'
  }
  properties: {
    adminUserEnabled: false
    publicNetworkAccess: 'Enabled'
    roleAssignmentMode: 'LegacyRegistryPermissions'
  }
  tags: {
    project: 'splitpay'
    team: 'g1'
  }
}

// Consumption environment for the API and frontend.
resource containerEnvironment 'Microsoft.App/managedEnvironments@2026-01-01' = {
  name: environmentName
  location: location
  properties: {
    zoneRedundant: false
    workloadProfiles: [
      {
        name: 'Consumption'
        workloadProfileType: 'Consumption'
      }
    ]
  }
  tags: {
    project: 'splitpay'
    team: 'g1'
  }
}

// Existing university-managed identity is not recreated here.
output registryName string = registry.name
output registryLoginServer string = registry.properties.loginServer
output environmentName string = containerEnvironment.name
