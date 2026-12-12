
targetScope = 'resourceGroup'

// Azure region and shared networking.
param location string = 'westeurope'
param virtualNetworkName string = 'smd-g1-vnet'
param privateDnsZoneName string = 'splitpay.private.postgres.database.azure.com'

// Database administrator credentials.
param administratorLogin string = 'splitpayadmin'

@secure()
param administratorPassword string

// Stable, globally unique server name.
var serverName = 'smd-g1-pg-${uniqueString(resourceGroup().id)}'

// Existing infrastructure from infra.bicep.
resource virtualNetwork 'Microsoft.Network/virtualNetworks@2024-05-01' existing = {
  name: virtualNetworkName
}

resource postgresSubnet 'Microsoft.Network/virtualNetworks/subnets@2024-05-01' existing = {
  parent: virtualNetwork
  name: 'postgresql'
}

resource postgresDns 'Microsoft.Network/privateDnsZones@2024-06-01' existing = {
  name: privateDnsZoneName
}

// Persistent PostgreSQL server.
resource postgresServer 'Microsoft.DBforPostgreSQL/flexibleServers@2024-08-01' = {
  name: serverName
  location: location
  sku: {
    name: 'Standard_B1ms'
    tier: 'Burstable'
  }
  properties: {
    version: '17'
    administratorLogin: administratorLogin
    administratorLoginPassword: administratorPassword
    storage: {
      storageSizeGB: 32
      autoGrow: 'Disabled'
    }
    backup: {
      backupRetentionDays: 7
      geoRedundantBackup: 'Disabled'
    }
    highAvailability: {
      mode: 'Disabled'
    }
    network: {
      delegatedSubnetResourceId: postgresSubnet.id
      privateDnsZoneArmResourceId: postgresDns.id
      publicNetworkAccess: 'Disabled'
    }
  }
  tags: {
    project: 'splitpay'
    team: 'g1'
  }
}

// Application database.
resource splitpayDatabase 'Microsoft.DBforPostgreSQL/flexibleServers/databases@2024-08-01' = {
  parent: postgresServer
  name: 'splitpay'
  properties: {
    charset: 'UTF8'
    collation: 'en_US.utf8'
  }
}

output postgresServerName string = postgresServer.name
output postgresHost string = postgresServer.properties.fullyQualifiedDomainName
output databaseName string = splitpayDatabase.name
