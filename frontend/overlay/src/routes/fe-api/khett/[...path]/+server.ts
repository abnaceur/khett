import { error } from '@sveltejs/kit';
import { BASE_API_URL } from '$lib/utils/constants';
import type { RequestHandler } from './$types';
const proxy: RequestHandler = async ({ request, params, locals, fetch, url }) => {
  if (!(await locals.getUser())) error(401, 'Sign in first');
  if (!['GET', 'HEAD'].includes(request.method) && request.headers.get('origin') !== url.origin) error(403, 'Invalid request origin');
  const path = params.path || '';
  if (!/^[a-zA-Z0-9\-/.]+$/.test(path) || path.includes('..') || path.startsWith('/')) error(400, 'Invalid resource path');
  const headers = new Headers();
  if (request.headers.has('content-type')) headers.set('content-type', request.headers.get('content-type')!);
  // Rest parameters omit the terminal slash. Django's slash redirect would turn
  // a POST into a GET, making an upload appear successful without saving it.
  const backendPath = /\.(pdf|docx|xlsx|csv)$/.test(path) ? path : path.replace(/\/$/, '') + '/';
  const response = await fetch(`${BASE_API_URL}/khett/${backendPath}${url.search}`, { method: request.method, headers, redirect: 'error', body: ['GET','HEAD'].includes(request.method) ? undefined : await request.arrayBuffer() });
  const out = new Headers({ 'Cache-Control': 'no-store' });
  for (const key of ['content-type','content-disposition']) if (response.headers.has(key)) out.set(key,response.headers.get(key)!);
  return new Response(response.body, { status: response.status, headers: out });
};
export const GET = proxy;
export const POST = proxy;
export const PATCH = proxy;
