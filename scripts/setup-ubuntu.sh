#!/usr/bin/env bash

set -euo pipefail

if [[ "$EUID" -eq 0 ]]; then
    echo "Run this script as a normal sudo-enabled user."
    exit 1
fi

if [[ ! -f /etc/os-release ]]; then
    echo "Unable to identify operating system."
    exit 1
fi

source /etc/os-release

if [[ "$ID" != "ubuntu" ]]; then
    echo "This script supports Ubuntu only."
    exit 1
fi

echo "Installing host prerequisites..."

sudo apt-get update

sudo apt-get install -y \
    ca-certificates \
    curl \
    git \
    python3 \
    python3-venv \
    htop

echo "Configuring Docker repository..."

sudo install -m 0755 -d /etc/apt/keyrings

sudo curl -fsSL \
    https://download.docker.com/linux/ubuntu/gpg \
    -o /etc/apt/keyrings/docker.asc

sudo chmod a+r /etc/apt/keyrings/docker.asc

sudo tee /etc/apt/sources.list.d/docker.sources \
    > /dev/null <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: ${UBUNTU_CODENAME:-$VERSION_CODENAME}
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF

sudo apt-get update

echo "Installing Docker Engine..."

sudo apt-get install -y \
    docker-ce \
    docker-ce-cli \
    containerd.io \
    docker-buildx-plugin \
    docker-compose-plugin

sudo systemctl enable --now docker

echo "Configuring user permissions..."

sudo usermod -aG docker "$USER"

echo "Docker installation complete."

sudo docker --version
sudo docker compose version

echo "Log out and reconnect before using Docker without sudo."
