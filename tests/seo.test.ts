import { test } from 'node:test';
import assert from 'node:assert/strict';
import { breadcrumbs, serialise, siteGraph, articleLd } from '../src/lib/seo.ts';

test('serialise keeps content from closing the script tag', () => {
  assert.ok(!serialise({ a: '</script><b>' }).includes('<'));
});

test('breadcrumbs start at position 1 and use trailing-slash URLs', () => {
  const b = breadcrumbs([{ name: 'Home', path: '/' }, { name: 'Blog', path: '/blog' }]) as any;
  assert.equal(b.itemListElement[1].position, 2);
  assert.equal(b.itemListElement[1].item, 'https://www.rosevillenewchurch.com.au/blog/');
});

test('site graph names the church, the charity and the website', () => {
  const g = (siteGraph() as any)['@graph'];
  assert.deepEqual(g.map((x: any) => x['@id'].split('#')[1]), ['organization', 'church', 'website']);
});

test('articles carry author, date and publisher', () => {
  const a = articleLd({ title: 'T', description: 'D', path: '/blog/t', published: new Date('2023-07-04'), authorName: 'A' }) as any;
  assert.equal(a['@type'], 'BlogPosting');
  assert.equal(a.author.name, 'A');
  assert.equal(a.datePublished, '2023-07-04T00:00:00.000Z');
});
