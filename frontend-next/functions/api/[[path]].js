// Cloudflare Pages Function：把同域 /api/* 原样转发到 Railway 后端。
// 作用：消除跨域预检（OPTIONS）、复用页面连接、统一走 CF 边缘。
// 部署：Pages 项目根目录为 frontend-next 时自动识别 functions/api/[[path]].js。
// 覆盖回源：Pages 项目环境变量 API_ORIGIN 可改，默认指向当前生产服务。

const DEFAULT_API_ORIGIN = 'https://happy-perfection-production-d37cb11b.up.railway.app';

export async function onRequest(context) {
  const { request, env } = context;
  const origin = (env && env.API_ORIGIN) || DEFAULT_API_ORIGIN;
  const incoming = new URL(request.url);
  const target = new URL(incoming.pathname + incoming.search, origin);

  const headers = new Headers(request.headers);
  headers.delete('host');

  const init = {
    method: request.method,
    headers,
    redirect: 'manual',
  };

  if (request.method !== 'GET' && request.method !== 'HEAD') {
    init.body = request.body;
  }

  return fetch(new Request(target.toString(), init));
}
