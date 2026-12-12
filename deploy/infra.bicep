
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
    roleAssignmentMode: 'LegacyRegistryPermissions'
  }
  tags: {
    project: 'splitpay'
    team: 'g1'
  }
}


resource virtualNetwork 'Microsoft.Network/virtualNetworks@2024-05-01' = {
  name: 'smd-g1-vnet'
  location: location
  properties: {
    addressSpace: {
      addressPrefixes: [
        '10.42.0.0/24'
      ]
    }
    subnets: [
      {
        name: 'container-apps'
        properties: {
          addressPrefix: '10.42.0.0/27'
          delegations: [
            {
              name: 'container-apps-delegation'
              properties: {
                serviceName: 'Microsoft.App/environments'
              }
            }
          ]
        }
      }
      {
        name: 'postgresql'
        properties: {
          addressPrefix: '10.42.0.32/28'
          delegations: [
            {
              name: 'postgresql-delegation'
              properties: {
                serviceName: 'Microsoft.DBforPostgreSQL/flexibleServers'
              }
            }
          ]
        }
      }
    ]
  }
}

// Hosts the frontend and backend Container Apps.
// Applications and PostgreSQL are added in later stages.
resource containerEnvironment 'Microsoft.App/managedEnvironments@2026-01-01' = {
  name: environmentName
  location: location
  properties: {
    zoneRedundant: false
    vnetConfiguration: {
    infrastructureSubnetId: resourceId('Microsoft.Network/virtualNetworks/subnets', virtualNetwork.name, 'container-apps')
    internal: false
  }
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


 // Private DNS zone for PostgreSQL Flexible Server.
resource postgresDns 'Microsoft.Network/privateDnsZones@2024-06-01' = {
  name: 'splitpay.private.postgres.database.azure.com'
  location: 'global'
  tags: {
    project: 'splitpay'
    team: 'g1'
  }
}

// Allow resources inside our VNet to resolve PostgreSQL addresses.
resource postgresDnsLink 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2024-06-01' = {
  parent: postgresDns
  name: 'smd-g1-postgres-link'
  location: 'global'
  properties: {
    registrationEnabled: false
    virtualNetwork: {
      id: virtualNetwork.id
    }
  }
}

// Dedicated identity for pulling Docker images from ACR.
resource imagePullIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'smd-g1-acr-pull'
  location: location
  tags: {
    project: 'splitpay'
    team: 'g1'
  }
}

output registryName string = registry.name
output registryLoginServer string = registry.properties.loginServer
output environmentName string = containerEnvironment.name
output imagePullIdentityId string = imagePullIdentity.id
output imagePullPrincipalId string = imagePullIdentity.properties.principalId
output postgresPrivateDnsZoneId string = postgresDns.id
