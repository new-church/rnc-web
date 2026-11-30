import type { APIRoute } from 'astro';
import { getCollection } from 'astro:content';

const SITE = 'https://www.rosevillenewchurch.com.au';
const esc = (s: string) => s.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&apos;' })[c]!);

/** RSS feed of the blog, newest first. */
export const GET: APIRoute = async () => {
  const posts = (await getCollection('blog'))
    .filter((p) => !p.data.draft)
    .sort((a, b) => b.data.publishDate.valueOf() - a.data.publishDate.valueOf());
  const items = posts
    .map((p) => {
      const url = `${SITE}/blog/${p.id}/`;
      return `<item><title>${esc(p.data.title)}</title><link>${url}</link><guid isPermaLink="true">${url}</guid><pubDate>${p.data.publishDate.toUTCString()}</pubDate><description>${esc(p.data.description)}</description></item>`;
    })
    .join('');
  const xml = `<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel><title>Roseville New Church blog</title><link>${SITE}/blog/</link><description>Reflections from Roseville New Church on life after death, prayer, the Bible and Swedenborg.</description><language>en-AU</language><atom:link href="${SITE}/blog/rss.xml" rel="self" type="application/rss+xml"/>${items}</channel></rss>`;
  return new Response(xml, { headers: { 'Content-Type': 'application/rss+xml; charset=utf-8', 'Cache-Control': 'public, s-maxage=3600' } });
};
