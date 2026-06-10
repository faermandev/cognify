#!/bin/bash
set -e

echo "==> Updating system packages"
sudo apt-get update -y
sudo apt-get upgrade -y

echo "==> Installing dependencies"
sudo apt-get install -y git curl nginx certbot python3-certbot-nginx

echo "==> Installing Docker"
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER

echo "==> Installing Docker Compose plugin"
sudo apt-get install -y docker-compose-plugin

echo "==> Cloning repository"
# Replace with your actual repository URL
git clone https://github.com/YOUR_USER/YOUR_REPO.git /home/ubuntu/cognify
cd /home/ubuntu/cognify

echo "==> Creating backend .env"
cat > /home/ubuntu/cognify/backend/.env <<EOF
OPENAI_API_KEY=sk-...
FRONTEND_URL=https://YOUR_VERCEL_URL.vercel.app
CHROMA_HOST=chromadb
CHROMA_PORT=8000
EOF

echo ""
echo "Edit /home/ubuntu/cognify/backend/.env with your actual values, then run:"
echo "  cd /home/ubuntu/cognify && docker compose -f docker-compose.prod.yml up -d --build"
echo ""
echo "Then configure nginx:"
echo "  sudo cp /home/ubuntu/cognify/deploy/nginx.conf /etc/nginx/sites-available/cognify"
echo "  sudo ln -s /etc/nginx/sites-available/cognify /etc/nginx/sites-enabled/"
echo "  sudo nginx -t && sudo systemctl reload nginx"
