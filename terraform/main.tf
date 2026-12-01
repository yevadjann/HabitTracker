# 1. Required provider
terraform {
  required_providers {
    render = {
      source  = "render-oss/render"
      version = "~> 1.9"
    }
  }
}

# 2. Provider configuration
provider "render" {
  api_key  = var.render_api_key
  owner_id = var.render_owner_id
}

# 3. Input variables (values are in terraform.tfvars)
variable "render_api_key" {
  description = "Render API key"
  type        = string
  sensitive   = true
}

variable "render_owner_id" {
  description = "Render owner (workspace) ID"
  type        = string
}

# 4. PostgreSQL database
resource "render_postgres" "db" {
  name    = "habittracker-pgdb2"
  plan    = "free"
  version = "18"
  region  = "frankfurt"
}

# 5. Web service - Docker image from GHCR
resource "render_web_service" "app" {
  name   = "habittracker-app"
  plan   = "free"
  region = "frankfurt"

  runtime_source = {
    image = {
      image_url = "ghcr.io/yevadjann/habit-tracker-app"
      tag       = "latest"
    }
  }

  env_vars = {
    "DATABASE_URL" = {
      value = replace(render_postgres.db.connection_info.internal_connection_string, "/^postgres(ql)?:/", "postgresql+psycopg2:")
    }
    "PORT" = {
      value = "5000"
    }
  }
}

# 6. Outputs
output "app_url" {
  value = render_web_service.app.url
}
