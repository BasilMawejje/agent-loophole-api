variable "app_env" {
  type        = string
  default     = "development"
  description = "The deployment target environment (development or production)"
}

# 1. Merge the configurations and save them as a local YAML file
resource "local_file" "merged_compose" {
  filename = "${path.module}/docker-compose.generated.yml"
  
  # Merging maps and converting back into a valid YAML string
  content  = yamlencode(
    merge(
      yamldecode(file("${path.module}/../docker-compose.yml")),
      yamldecode(file(var.app_env == "production" ? "${path.module}/../docker-compose.prod.yml" : "${path.module}/../docker-compose.dev.yml"))
    )
  )
}

resource "dockercompose_project" "agent-loophole-api" {
    name = "agent-loophole-api"
    remove_volumes_on_destroy = true

    # Pass the file path from the local_file resource
    compose_file = local_file.merged_compose.filename
}
