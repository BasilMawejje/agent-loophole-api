terraform {
    required_version = ">=1.0"
    required_providers {
        dockercompose = {
            source = "xRizur/dockercompose"
            version = "~> 1.1"
        }
    }
}

provider "dockercompose" {
  host = "unix:///var/run/docker.sock"
}
