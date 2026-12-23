#!/bin/sh
# Prepare a new Ubuntu server. Paste this whole file into "Launch script" when you create it in Lightsail.
set -eu
# Building the web app needs more memory than a 2 GB server has free.
fallocate -l 2G /swapfile
chmod 600 /swapfile
mkswap /swapfile
swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y docker.io docker-compose-v2 docker-buildx git curl
systemctl enable --now docker
git clone https://github.com/kashish2210/Twiggy-twillight.git /home/ubuntu/twiggy
chown -R ubuntu:ubuntu /home/ubuntu/twiggy
touch /home/ubuntu/server-is-ready
