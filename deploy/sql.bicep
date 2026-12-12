
targetScope = 'resourceGroup'

param location string = 'westeurope'

param administratorLogin string = 'splitpayadmin'

@secure()
param administratorPassword string

// Globally unique Azure SQL logical server name.
var serverName = 'smd-g1-sql-${uniqueString(resourceGroup().id)}'

// Azure SQL logical server.
resource sqlServer 'Microsoft.Sql/servers@2025-01-01' = {
  name: serverName
  location: location
  properties: {
    administratorLogin: administratorLogin
    administratorLoginPassword: administratorPassword
    version: '12.0'
    minimalTlsVersion: '1.2'
    // Public SQL access is enabled for the course deployment.
    // The Azure-services firewall rule is configured separately
    // using the Azure CLI, following the course lab.
    publicNetworkAccess: 'Enabled'
  }
  tags: {
    project: 'splitpay'
    team: 'g1'
  }
}

// Low-cost Azure SQL Database serverless.
resource sqlDatabase 'Microsoft.Sql/servers/databases@2023-08-01' = {
  parent: sqlServer
  name: 'splitpay-free'
  location: location
  sku: {
    name: 'GP_S_Gen5'
    tier: 'GeneralPurpose'
    family: 'Gen5'
    capacity: 2
  }
  properties: {
    useFreeLimit: true
    freeLimitExhaustionBehavior: 'AutoPause'
    autoPauseDelay: 60
    minCapacity: json('0.5')
    requestedBackupStorageRedundancy: 'Local'
    zoneRedundant: false
  }
  tags: {
    project: 'splitpay'
    team: 'g1'
  }
}

output sqlServerName string = sqlServer.name
output sqlServerHost string = sqlServer.properties.fullyQualifiedDomainName
output databaseName string = sqlDatabase.name
