import { redirect, error } from '@sveltejs/kit';
import { BASE_API_URL } from '$lib/utils/constants';
export const load = async ({ locals, fetch, url }) => {
  const user = await locals.getUser();
  if (!user) redirect(302, '/login?next=/workspace');
  const response = await fetch(`${BASE_API_URL}/khett/organizations/`);
  if (!response.ok) error(response.status, 'Unable to load your organizations');
  const organizations = await response.json();
  const selected = organizations.find((o: any) => o.id === url.searchParams.get('org')) || organizations[0];
  let dashboard = null;
  if (selected) {
    const r = await fetch(`${BASE_API_URL}/khett/${selected.id}/dashboard/`);
    if (!r.ok) error(r.status, 'Unable to load the governance workspace');
    dashboard = await r.json();
  }
  return { user, organizations, selected, dashboard };
};
