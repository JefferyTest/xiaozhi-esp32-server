#!/usr/bin/env bash
# 构建 manager-mobile 移动端智控台 H5 静态站点镜像：
#   Dockerfile-mobile-h5 多阶段构建：node 20 + pnpm 构建 uni-app H5 -> nginx 托管静态文件
#
# 重要：H5 的后端 API 地址在【构建时】编译进 JS，运行时无法更改。
#       请用 --server-url 指定可访问到 manager-api 的地址（默认取 env/.env 里的值）。
#       例如后端在 192.168.1.10:8002，则 --server-url http://192.168.1.10:8002
#
# 用法：
#   ./build-mobile-h5-image.sh [选项] [镜像名或镜像:标签]
#
# 参数：
#   [镜像名或镜像:标签]      可选位置参数，指定最终镜像的仓库名或完整标签
#
# 选项：
#   -t, --tag TAG           最终镜像标签，默认 xiaozhi-esp32-server:mobile_h5_latest
#                           可只写标签名（如 -t 1.0.0），自动拼成默认仓库名
#   -s, --server-url URL    后端 API 地址，构建时写入 H5（如 http://192.168.1.10:8002）
#                           不传则使用 env/.env 里现有的 VITE_SERVER_BASEURL
#       --no-cache          构建时不使用缓存
#       --platform ARCH     指定目标平台，如 linux/amd64、linux/arm64
#       --network MODE      构建时容器网络模式，默认 host（避免 WSL2/容器内 DNS 解析失败）
#   -h, --help              显示帮助
#
# 示例：
#   ./build-mobile-h5-image.sh
#   ./build-mobile-h5-image.sh -s http://192.168.1.10:8002
#   ./build-mobile-h5-image.sh -t 1.0.0 -s http://192.168.1.10:8002
#   ./build-mobile-h5-image.sh --no-cache --platform linux/amd64
#
# 运行（映射 80 端口到宿主机 9001）：
#   docker run -d --name xiaozhi-mobile-h5 -p 9001:80 xiaozhi-esp32-server:mobile_h5_latest
#   浏览器访问 http://localhost:9001

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

DEFAULT_IMAGE_REPO="xiaozhi-esp32-server"
DEFAULT_IMAGE_TAG="mobile_h5_latest"
IMAGE_TAG_ARG=""
POSITIONAL=""
IMAGE_TAG=""
SERVER_URL=""
NO_CACHE_ARG=""
PLATFORM_ARG=""
NETWORK_ARG="--network host"

usage() {
    sed -n '2,35p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        -t|--tag)
            [[ $# -ge 2 ]] || { echo "错误: $1 需要参数" >&2; exit 1; }
            IMAGE_TAG_ARG="$2"; shift 2 ;;
        -s|--server-url)
            [[ $# -ge 2 ]] || { echo "错误: $1 需要参数" >&2; exit 1; }
            SERVER_URL="$2"; shift 2 ;;
        --no-cache)
            NO_CACHE_ARG="--no-cache"; shift ;;
        --platform)
            [[ $# -ge 2 ]] || { echo "错误: $1 需要参数" >&2; exit 1; }
            PLATFORM_ARG="--platform $2"; shift 2 ;;
        --network)
            [[ $# -ge 2 ]] || { echo "错误: $1 需要参数" >&2; exit 1; }
            NETWORK_ARG="--network $2"; shift 2 ;;
        -h|--help)
            usage; exit 0 ;;
        -*)
            echo "错误: 未知参数 $1" >&2; usage >&2; exit 1 ;;
        *)
            if [[ -n "$POSITIONAL" ]]; then
                echo "错误: 多余的位置参数 $1" >&2; usage >&2; exit 1
            fi
            POSITIONAL="$1"; shift ;;
    esac
done

resolve_image_tag() {
    local repo="$DEFAULT_IMAGE_REPO" tag="$DEFAULT_IMAGE_TAG"
    if [[ -n "$POSITIONAL" ]]; then
        if [[ "$POSITIONAL" == *:* ]]; then
            repo="${POSITIONAL%:*}"; tag="${POSITIONAL##*:}"
        else
            repo="$POSITIONAL"
        fi
    fi
    if [[ -n "$IMAGE_TAG_ARG" ]]; then
        if [[ "$IMAGE_TAG_ARG" == *:* ]]; then
            local arg_repo="${IMAGE_TAG_ARG%:*}" arg_tag="${IMAGE_TAG_ARG##*:}"
            if [[ -n "$POSITIONAL" && "$POSITIONAL" == *:* && "$POSITIONAL" != "$IMAGE_TAG_ARG" ]]; then
                echo "错误: -t $IMAGE_TAG_ARG 与位置参数 $POSITIONAL 指定的镜像不一致" >&2; exit 1
            fi
            repo="$arg_repo"; tag="$arg_tag"
        else
            tag="$IMAGE_TAG_ARG"
        fi
    fi
    [[ -z "$repo" || -z "$tag" ]] && { echo "错误: 镜像仓库名或标签不能为空" >&2; exit 1; }
    IMAGE_TAG="${repo}:${tag}"
}
resolve_image_tag

if ! command -v docker >/dev/null 2>&1; then
    echo "错误: 未找到 docker 命令，请先安装 Docker" >&2; exit 1
fi
if ! docker info >/dev/null 2>&1; then
    echo "错误: Docker 服务未启动或当前用户无权限访问 Docker" >&2; exit 1
fi
if [[ ! -f Dockerfile-mobile-h5 ]]; then
    echo "错误: 未在 $SCRIPT_DIR 找到 Dockerfile-mobile-h5" >&2; exit 1
fi

SERVER_URL_ARG=""
if [[ -n "$SERVER_URL" ]]; then
    SERVER_URL_ARG="--build-arg H5_SERVER_URL=$SERVER_URL"
    echo "后端地址（构建参数）: $SERVER_URL"
else
    echo "后端地址: 使用 env/.env 里的现有值（构建日志会打印确认）"
fi

echo "=========================================="
echo "仓库目录: $SCRIPT_DIR"
echo "输出镜像: $IMAGE_TAG"
echo "构建网络: $NETWORK_ARG"
echo "=========================================="

echo "[1/1] 构建 H5 静态站点镜像: $IMAGE_TAG"
# shellcheck disable=SC2086
docker build $NO_CACHE_ARG $PLATFORM_ARG $NETWORK_ARG \
    -f Dockerfile-mobile-h5 \
    $SERVER_URL_ARG \
    -t "$IMAGE_TAG" \
    .

echo "=========================================="
echo "构建完成: $IMAGE_TAG"
docker image ls --filter "reference=${IMAGE_TAG%%:*}" --format "table {{.Repository}}\t{{.Tag}}\t{{.ID}}\t{{.CreatedSince}}\t{{.Size}}"
echo ""
echo "运行容器（映射宿主机 9001 端口）:"
echo "  docker run -d --name xiaozhi-mobile-h5 -p 9001:80 $IMAGE_TAG"
echo "  然后访问 http://localhost:9001"
echo "=========================================="
