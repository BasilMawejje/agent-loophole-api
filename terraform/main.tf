resource "dockercompose_project" "production-api" {
    name = "production-api"
    compose_file = "${path.module}../docker-compose.yml"
    remove_volumes_on_destroy = true
}
