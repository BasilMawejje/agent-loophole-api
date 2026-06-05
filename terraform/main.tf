resource "dockercompose_project" "agent-loophole-api" {
    name = "agent-loophole-api"
    compose_file = "${path.module}../docker-compose.yml"
    remove_volumes_on_destroy = true
}
