#!/usr/bin/env bash
# 拉取最新 web 镜像，并通过 docker-compose_all.yml 只重建 web 服务。
#
# 用法：
#   ./restart-web-service.sh [选项]
#
# 选项：
#   -f, --file FILE     指定 compose 文件（默认 C:/Users/wangkang/Desktop/docker-compose_all.yml）
#   -s, --service NAME  指定 web 服务名（默认 xiaozhi-esp32-server-web）
#   -i, --image IMAGE   指定要拉取并使用的镜像
#                       （默认 registry.cn-hangzhou.aliyuncs.com/wk-tools/xiaozhi-esp32-server:web_1.0.0）
#   --no-pull           跳过拉取镜像，直接用本地已有镜像重建 web 服务
#   -h, --help          显示帮助
#
# 示例：
#   ./restart-web-service.sh
#   ./restart-web-service.sh --no-pull
#   ./restart-web-service.sh -f C:/Users/wangkang/Desktop/docker-compose_all.yml
#
# 说明：
#   1. 脚本只操作 web 服务：xiaozhi-esp32-server-web。
#   2. 使用 --no-deps --force-recreate 重建 web 容器，不会重启 db/redis/server。
#   3. 镜像通过临时 compose override 注入，不会修改桌面的 docker-compose_all.yml。
#   4. compose 文件中的 web 端口是 9002:8002，重启后访问 http://localhost:9002。

set -euo pipefail

COMPOSE_FILE="C:/Users/wangkang/Desktop/docker-compose_all.yml"
SERVICE="xiaozhi-esp32-server-web"
IMAGE="registry.cn-hangzhou.aliyuncs.com/wk-tools/xiaozhi-esp32-server:web_1.0.0"
NO_PULL=false

usage() {
    sed -n '2,24p' "$0" | sed 's/^# \{0,1\}//'
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        -f|--file)
            [[ $# -ge 2 ]] || { echo "错误: $1 需要参数" >&2; exit 1; }
            COMPOSE_FILE="$2"; shift 2 ;;
        -s|--service)
            [[ $# -ge 2 ]] || { echo "错误: $1 需要参数" >&2; exit 1; }
            SERVICE="$2"; shift 2 ;;
        -i|--image)
            [[ $# -ge 2 ]] || { echo "错误: $1 需要参数" >&2; exit 1; }
            IMAGE="$2"; shift 2 ;;
        --no-pull)
            NO_PULL=true; shift ;;
        -h|--help)
            usage; exit 0 ;;
        -*)
            echo "错误: 未知参数 $1" >&2
            usage >&2
            exit 1 ;;
        *)
            echo "错误: 未知参数 $1（本脚本不接受位置参数）" >&2
            usage >&2
            exit 1 ;;
    esac
done

# Git Bash 中如果用户传的是 /c/Users/...，转成 Windows Docker CLI 可识别的 C:/Users/...
normalize_win_path() {
    local p="$1"
    if [[ "$p" =~ ^/([a-zA-Z])/(.*)$ ]]; then
        echo "${BASH_REMATCH[1]^}:/${BASH_REMATCH[2]}"
    else
        echo "$p"
    fi
}

COMPOSE_FILE="$(normalize_win_path "$COMPOSE_FILE")"

if ! command -v docker >/dev/null 2>&1; then
    echo "错误: 未找到 docker 命令，请先安装 Docker" >&2
    exit 1
fi

if ! docker info >/dev/null 2>&1; then
    echo "错误: Docker 服务未启动或当前用户无权限访问 Docker" >&2
    exit 1
fi

if docker compose version >/dev/null 2>&1; then
    COMPOSE=(docker compose)
elif command -v docker-compose >/dev/null 2>&1; then
    COMPOSE=(docker-compose)
else
    echo "错误: 未找到 docker compose 或 docker-compose 命令" >&2
    exit 1
fi

if [[ ! -f "$COMPOSE_FILE" ]]; then
    echo "错误: compose 文件不存在: $COMPOSE_FILE" >&2
    exit 1
fi

if ! "${COMPOSE[@]}" -f "$COMPOSE_FILE" config --services 2>/dev/null | grep -qx "$SERVICE"; then
    echo "错误: compose 文件中未找到服务: $SERVICE" >&2
    echo "可用服务：" >&2
    "${COMPOSE[@]}" -f "$COMPOSE_FILE" config --services >&2 || true
    exit 1
fi

COMPOSE_DIR="$(cd "$(dirname "$COMPOSE_FILE")" && pwd)"
UPLOAD_DIR="$COMPOSE_DIR/uploadfile"
mkdir -p "$UPLOAD_DIR"

# 用临时 override 强制指定镜像，避免修改用户桌面的 compose 文件。
OVERRIDE_FILE="$(mktemp "${TMPDIR:-/tmp}/xiaozhi-web-override.XXXXXX.yml")"
trap 'rm -f "$OVERRIDE_FILE"' EXIT

cat > "$OVERRIDE_FILE" <<EOF
services:
  ${SERVICE}:
    image: ${IMAGE}
EOF

echo "=========================================="
echo "Compose 文件: $COMPOSE_FILE"
echo "服务:         $SERVICE"
echo "镜像:         $IMAGE"
echo "挂载目录:     $UPLOAD_DIR"
echo "=========================================="

if [[ "$NO_PULL" == true ]]; then
    echo "[1/3] 跳过拉取镜像（--no-pull）"
else
    echo "[1/3] 拉取镜像: $IMAGE"
    "${COMPOSE[@]}" -f "$COMPOSE_FILE" -f "$OVERRIDE_FILE" pull "$SERVICE"
fi

echo "[2/3] 只重建并启动 web 服务（不重启 db/redis/server）"
"${COMPOSE[@]}" -f "$COMPOSE_FILE" -f "$OVERRIDE_FILE" up -d --no-deps --force-recreate "$SERVICE"

echo "[3/3] 当前服务状态"
"${COMPOSE[@]}" -f "$COMPOSE_FILE" -f "$OVERRIDE_FILE" ps "$SERVICE"

echo ""
echo "完成。智控台访问地址: http://localhost:9002"
echo "查看日志: docker logs -f --tail 100 xiaozhi-esp32-server-web"
echo "=========================================="
