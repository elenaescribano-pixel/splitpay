targetScope = 'resourceGroup'

// Shared Azure region.
param location string = 'westeurope'

// Azure SQL administrator password.
// Supplied securely at deployment time.
@secure()
param administratorPassword string

// Step 1: Basic Container Registry and
// Container Apps Consumption environment.
module infrastructure 'infra.bicep' = {
  name: 'splitpay-infrastructure'
  params: {
    location: location
  }
}

// Step 2: Azure SQL Database serverless.
module database 'sql.bicep' = {
  name: 'splitpay-database'
  params: {
    location: location
    administratorPassword: administratorPassword
  }
}

// Deployment outputs.
output registryLoginServer string = infrastructure.outputs.registryLoginServer
output sqlServerHost string = database.outputs.sqlServerHost
output databaseName string = database.outputs.databaseName
