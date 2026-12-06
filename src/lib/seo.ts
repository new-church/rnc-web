/** Builders for schema.org JSON-LD. Pages pass the results to BaseLayout's `jsonLd` prop. */
import type { SiteEvent } from './events';

export const SITE = 'https://www.rosevillenewchurch.com.au';
export const ORG_ID = `${SITE}/#organization`;
export const CHURCH_ID = `${SITE}/#church`;
export const WEBSITE_ID = `${SITE}/#website`;

/** The church elsewhere on the web. The first is its Google Business Profile (Google knowledge-graph id). */
const SAME_AS = [
  'https://www.google.com/search?kgmid=/g/1t_tkfsy',
  'https://www.facebook.com/RosevilleNewChurch',
  'https://www.instagram.com/rosevillenewchurch/',
];

const abs = (path: string) => new URL(path, SITE).href;

export const address = {
  '@type': 'PostalAddress',
  streetAddress: '2B Shirley Rd',
  addressLocality: 'Roseville',
  addressRegion: 'NSW',
  postalCode: '2069',
  addressCountry: 'AU',
} as const;

/** The church, the charity behind it and the website. Output once, on the home page; other pages refer to these ids. */
export function siteGraph(): object {
  return {
    '@context': 'https://schema.org',
    '@graph': [
      {
        '@type': 'Organization',
        '@id': ORG_ID,
        name: 'The Sydney Society of The New Church',
        alternateName: 'Roseville New Church',
        url: `${SITE}/`,
        logo: abs('/brand/icon-512.png'),
        taxID: '39 929 678 230',
        identifier: { '@type': 'PropertyValue', propertyID: 'ABN', value: '39 929 678 230' },
        address,
        email: 'admin@rosevillenewchurch.com.au',
        telephone: '+61 2 9416 7026',
        sameAs: SAME_AS,
      },
      {
        '@type': ['Church', 'PlaceOfWorship'],
        '@id': CHURCH_ID,
        name: 'Roseville New Church',
        description:
          'A Swedenborgian church in Sydney. Sunday worship on the first and third Sundays at 10am, and everyone is welcome.',
        url: `${SITE}/`,
        image: abs('/images/church/exterior.jpg'),
        logo: abs('/brand/icon-512.png'),
        address,
        telephone: '+61 2 9416 7026',
        email: 'admin@rosevillenewchurch.com.au',
        areaServed: 'Sydney, Australia',
        parentOrganization: { '@id': ORG_ID },
        sameAs: SAME_AS,
        // The first and third Sunday of each month. Schema.org has no "nth weekday", so the days are listed as Sunday
        // and the description says which Sundays.
        openingHoursSpecification: {
          '@type': 'OpeningHoursSpecification',
          dayOfWeek: 'https://schema.org/Sunday',
          opens: '10:00',
          description: 'Sunday worship on the first and third Sundays of the month',
        },
      },
      {
        '@type': 'WebSite',
        '@id': WEBSITE_ID,
        url: `${SITE}/`,
        name: 'Roseville New Church',
        inLanguage: 'en-AU',
        publisher: { '@id': ORG_ID },
      },
    ],
  };
}

export type Crumb = { name: string; path: string };

export function breadcrumbs(items: Crumb[]): object {
  return {
    '@context': 'https://schema.org',
    '@type': 'BreadcrumbList',
    itemListElement: items.map((c, i) => ({
      '@type': 'ListItem',
      position: i + 1,
      name: c.name,
      item: abs(c.path.replace(/\/?$/, '/')),
    })),
  };
}

const iso = (d: Date) => d.toISOString();

/** The day before an exclusive all-day end date, as YYYY-MM-DD. */
const lastDay = (end: string, start: string) => {
  const d = new Date(new Date(`${end}T00:00:00Z`).getTime() - 86400_000).toISOString().slice(0, 10);
  return d < start ? start : d;
};

/** One calendar occurrence as a schema.org Event. */
export function eventLd(e: SiteEvent, opts: { url?: string; image?: string } = {}): object {
  const online = e.where === 'On Zoom' || e.where === 'Online';
  // Events held elsewhere (e.g. the Hurstville services) name their own place; the street address comes from the calendar.
  const elsewhere = e.location && !/shirley|roseville/i.test(e.location);
  const place = elsewhere
    ? { '@type': 'Place', name: e.location, address: e.location }
    : { '@type': 'Place', name: 'Roseville New Church', address };
  const location = online
    ? [{ '@type': 'VirtualLocation', url: e.info?.data.zoomlink ?? `${SITE}${e.href}` }]
    : [place];
  const images = [opts.image ?? e.image ?? '/images/church/exterior.jpg'].map(abs);
  return {
    '@context': 'https://schema.org',
    '@type': 'Event',
    name: e.displayTitle,
    description: e.summary || e.info?.data.summary || undefined,
    startDate: e.allDay ? e.start : iso(new Date(e.start)),
    endDate: e.end ? (e.allDay ? lastDay(e.end, e.start) : iso(new Date(e.end))) : undefined,
    eventStatus: e.cancelled ? 'https://schema.org/EventCancelled' : 'https://schema.org/EventScheduled',
    eventAttendanceMode: online
      ? 'https://schema.org/OnlineEventAttendanceMode'
      : 'https://schema.org/OfflineEventAttendanceMode',
    location,
    image: images,
    url: abs(opts.url ?? e.href),
    isAccessibleForFree: true,
    // Inline, not an @id reference: Google's Events check doesn't resolve references to the home page's graph.
    organizer: { '@type': 'Organization', name: 'Roseville New Church', url: `${SITE}/` },
    performer: { '@type': 'Organization', name: 'Roseville New Church' },
    offers: {
      '@type': 'Offer',
      url: abs(opts.url ?? e.href),
      price: '0',
      priceCurrency: 'AUD',
      availability: 'https://schema.org/InStock',
    },
  };
}

/** A blog post or article. */
export function articleLd(p: {
  type?: 'BlogPosting' | 'Article';
  title: string;
  description: string;
  path: string;
  published: Date;
  authorName?: string;
  authorPath?: string;
  image?: string;
}): object {
  return {
    '@context': 'https://schema.org',
    '@type': p.type ?? 'BlogPosting',
    headline: p.title,
    description: p.description,
    datePublished: iso(p.published),
    dateModified: iso(p.published),
    inLanguage: 'en-AU',
    mainEntityOfPage: abs(p.path.replace(/\/?$/, '/')),
    image: [abs(p.image ?? '/images/church/exterior.jpg')],
    author: p.authorName
      ? { '@type': 'Person', name: p.authorName, ...(p.authorPath ? { url: abs(p.authorPath) } : {}) }
      : { '@id': ORG_ID },
    publisher: { '@id': ORG_ID },
  };
}

/** Serialise for a <script type="application/ld+json"> tag. `<` is escaped so content can never close the tag. */
export const serialise = (data: object | object[]) => JSON.stringify(data).replace(/</g, '\\u003c');
