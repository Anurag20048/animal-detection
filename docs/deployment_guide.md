# Deployment

Use the README Windows setup steps. No Git remote exists in the extracted archive; its original README cited https://github.com/Anurag20048/animal-detection.git, but ownership and remote availability were not verified.

Optional Docker (CPU, installation not tested here):
```bash
docker build -t wildlife-monitor .
docker run --rm -p 127.0.0.1:8000:8000 -v wildlife-data:/data wildlife-monitor
```
Container webcam access and GPU runtime need separate host-specific configuration. Do not publish this app to a shared network; the enhanced API assumes a trusted local machine. Limit reverse proxy request sizes if later deploying. RTSP may block for camera/backend-specific timeouts; cancellation is cooperative. Configure authenticated access, TLS, network egress limits and rate limits before any public deployment. Legacy docker-compose.yml is retained for the original architecture, not the enhanced dashboard.

Git preparation after reviewing rights and authorizing publication:
```bash
git init
git add .gitignore README.md LICENSE wildlife web training scripts tests docs reports screenshots .github requirements*.txt *.bat Dockerfile .dockerignore backend frontend
git status
git diff --cached --stat
git commit -m "Enhance wildlife monitoring and local validation"
```
Review all input/outputs before committing. The original model is intentionally retained in the private ZIP; only add it after verifying redistribution rights. If using a verified authorized existing repository, clone it first, review differences, and use a separate feature branch. Add remote only after verifying actual repository URL and authorization; then push a feature branch for review. No remote was created or push performed. Do not force-push.
