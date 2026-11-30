// @ts-check
import { defineConfig } from 'astro/config';
import vercel from '@astrojs/vercel';
import tailwindcss from '@tailwindcss/vite';

import react from '@astrojs/react';
import { readFileSync, readdirSync } from 'node:fs';
import sitemap from '@astrojs/sitemap';

const SITE = 'https://www.rosevillenewchurch.com.au';

// Blog posts carry their publish date in front matter; the sitemap uses it as <lastmod>.
/** @type {Map<string, string>} */
const postDates = new Map();
for (const [url, d] of readdirSync('./src/content/blog')
    .filter((f) => f.endsWith('.md'))
    .map((f) => {
      const m = readFileSync(`./src/content/blog/${f}`, 'utf8').match(/^publishDate:\s*(\d{4}-\d{2}-\d{2})/m);
      return /** @type {[string, string | undefined]} */ ([`${SITE}/blog/${f.replace(/\.md$/, '')}/`, m?.[1]]);
    })) {
  if (d) postDates.set(url, d);
}

// Event series pages (/events/meditation, ...) are server-rendered, so the sitemap integration cannot see them.
// Every write-up in src/content/event-info without a hand-built `page:` has one.
const eventPages = readdirSync('./src/content/event-info')
  .filter((f) => f.endsWith('.md') && !f.startsWith('_'))
  .filter((f) => !/^page:/m.test(readFileSync(`./src/content/event-info/${f}`, 'utf8')))
  .map((f) => `${SITE}/events/${f.replace(/\.md$/, '')}/`);

// https://astro.build/config
export default defineConfig({
  // www is the live host; the apex redirects to it.
  site: 'https://www.rosevillenewchurch.com.au',
  adapter: vercel({ maxDuration: 300 }),
  // Refuse form posts that come from another site. This is Astro's default; it is written down so nobody turns it off.
  security: { checkOrigin: true },

  redirects: {
    '/about/governance': '/about/membership', // renamed 2026-11-26
    '/new-church': '/about/new-church', // intro page moved under About 2026-11-27
    // One sign-in page at /login (2026-11-25/26). Old links and bookmarks land there.
    '/account/code': '/login/code',
    '/login/verify': '/login',
    '/login/callback': '/login',
    '/join': '/events',
    '/join/sunday-worship': '/events/sunday-worship',
    '/join/open-discussion': '/events/open-discussion',
    '/join/read-and-reflect': '/events/read-and-reflect',
    '/join/meditation': '/events/meditation',
    '/join/family-retreat-2027': '/events/family-retreat',
    '/events/family-retreat-2027': '/events/family-retreat',
    // Old Wix pages (titles from the Wayback copy). Wix named them /blank-N and /about-N, and Google
    // still lists some of them. Each goes to the nearest page on this site.
    '/blank': '/about', // Understanding the Bible
    '/blank-1': '/about', // About
    '/blank-2': '/contact', // Contact
    '/blank-3': '/events', // Join Us
    '/blank-4': '/newsletters', // Newsletter
    '/about-3': '/about', // Road Map to the Bible
    '/about-5': '/about', // Meet our Minister
    '/services-4': '/events/sunday-worship', // What to Expect
    '/general-8': '/events', // Christmas Readings
    '/search': '/',
    '/newsletter': '/newsletters',
    '/meet-our-minister': '/about',
    // Old Wix blog URLs (/post/<slug>) keep their slugs under /blog.
    '/post/[slug]': '/blog/[slug]',
  },

  vite: {
    plugins: [tailwindcss()],
  },

  integrations: [
    react(),
    // Keep sign-in, admin, members-only account and API routes out of the sitemap, and the articles
    // index while it has no published posts (it redirects home). The blog holds
    // the migrated Wix posts, so it stays in.
    sitemap({
      filter: (page) => !/\/(admin|login|api|account|articles|subscribe\/confirm(ed)?)(\/|$)/.test(page),
      customPages: eventPages,
      serialize(item) {
        const d = postDates.get(item.url);
        if (d) item.lastmod = new Date(d).toISOString();
        return item;
      },
    }),
  ],
});