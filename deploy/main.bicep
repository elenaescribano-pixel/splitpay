
targetScope = 'resourceGroup'

// Shared deployment settings.
param location string = 'westeurope'

// Supplied securely when deploying PostgreSQL.
@secure()
param administratorPassword string

// Step 1: Registry, network, DNS, and identities.
module infrastructure 'infra.bicep' = {
  name: 'splitpay-infrastructure'
  params: {
    location: location
  }
}

// Step 2: PostgreSQL, after networking exists.
module database 'postgres.bicep' = {
  name: 'splitpay-database'
  params: {
    location: location
    administratorPassword: administratorPassword
  }
  dependsOn: [
    infrastructure
  ]
}

// Return useful deployment information.
output registryLoginServer string = infrastructure.outputs.registryLoginServer
output postgresHost string = database.outputs.postgresHost
output databaseName string = database.outputs.databaseName
