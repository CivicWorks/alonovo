import type { Handle } from '@sveltejs/kit';

// The site renders client-side (ssr = false), so <svelte:head> tags never reach
// the static HTML that Facebook, LinkedIn, WhatsApp etc. fetch for link previews.
// This hook writes Open Graph / Twitter tags into the prerendered HTML instead.

const SITE = 'https://alonovo.cooperation.org';

type Meta = { title: string; description: string; image: string; path?: string };

const DEFAULT: Meta = {
	title: 'Shopping For A Better World',
	description:
		'A free site that grades companies A–F on climate, animal welfare and LGBTQ equality, using public data. No sign-up, no ads.',
	image: '/og-blackfriday.png'
};

const PAGES: Record<string, Meta> = {
	'/blackfriday': {
		title: 'Black Friday 2026: Is your brand an A or an F?',
		description:
			'We graded 114 of this year’s most popular Black Friday products A–F on how their companies treat the climate, animals and LGBTQ people. Free, no sign-up, no ads.',
		image: '/og-blackfriday.png',
		path: '/blackfriday'
	}
};

const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');

function tags(m: Meta): string {
	const img = SITE + m.image;
	// url/canonical only for pages listed in PAGES: index.html is also the SPA
	// fallback for /company/*, which must not all claim to be the homepage.
	const urlTags = m.path
		? [`<link rel="canonical" href="${SITE + m.path}" />`, `<meta property="og:url" content="${SITE + m.path}" />`]
		: [];
	return [
		...urlTags,
		`<title>${esc(m.title)}</title>`,
		`<meta name="description" content="${esc(m.description)}" />`,
		`<meta property="og:type" content="website" />`,
		`<meta property="og:site_name" content="Shopping For A Better World" />`,
		`<meta property="og:title" content="${esc(m.title)}" />`,
		`<meta property="og:description" content="${esc(m.description)}" />`,
		`<meta property="og:image" content="${img}" />`,
		`<meta property="og:image:width" content="1200" />`,
		`<meta property="og:image:height" content="630" />`,
		`<meta property="og:image:alt" content="Black Friday 2026: Is your brand an A or an F? Grades A to F." />`,
		`<meta name="twitter:card" content="summary_large_image" />`,
		`<meta name="twitter:title" content="${esc(m.title)}" />`,
		`<meta name="twitter:description" content="${esc(m.description)}" />`,
		`<meta name="twitter:image" content="${img}" />`
	].join('\n\t\t');
}

export const handle: Handle = async ({ event, resolve }) => {
	const path = event.url.pathname.replace(/\.html$/, '').replace(/\/$/, '') || '/';
	const meta = PAGES[path] ?? DEFAULT;
	return resolve(event, {
		transformPageChunk: ({ html }) => html.replace('</head>', `\t${tags(meta)}\n\t</head>`)
	});
};
