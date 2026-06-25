terraform {
    required_version = ">=1.0"
    required_providers {
        dockercompose = {
            source = "xRizur/dockercompose"
            version = "~> 1.1"
        }

        local = {
            source = "hashicorp/local"
            version = "~> 2.4"
        }
    }
}

provider "dockercompose" {
  host = "unix:///var/run/docker.sock"
}
