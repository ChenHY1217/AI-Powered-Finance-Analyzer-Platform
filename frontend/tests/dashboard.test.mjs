import test from 'node:test';
import assert from 'node:assert/strict';
import { filterTransactions, periodFor, readRange, summarize } from '../src/utils/dashboard.ts';

test('income and zero entries count as transactions without reducing spending in either period', () => {
  const period = periodFor({ label: 'Last 7 days' }, '2026-12-19');
  const rows = [
    [12, 'Food', 20], [12, 'Income', -100],
    [13, 'Food', '15.00'], [13, 'Food', '-50.00'],
    [14, 'Travel', 10], [15, 'Income', -2000], [16, 'Other', 0],
  ].map(([day, category, amount]) => ({ timestamp: `2026-12-${day}T12:00:00`, category, amount }));
  assert.deepEqual(summarize(rows, period), {
    count: 5, spending: 25, change: 0.25,
    categories: [{ name: 'Food', value: 15 }, { name: 'Travel', value: 10 }],
  });
  assert.equal(summarize(rows, null).spending, 45);
  assert.deepEqual(summarize([rows[0], ...rows.slice(-2)], period),
    { count: 2, spending: 0, categories: [], change: null });
});

test('transaction filters intersect and preserve the order of matching rows', () => {
  const period = periodFor({ label: 'Last 7 days' }, '2026-12-19');
  const rows = [
    ['20', 'Green Market', 'Food'],
    ['19', 'Green Market', 'Food'],
    ['17', 'Green Market', 'Home'],
    ['15', 'Deli', 'Food'],
    ['13', 'Market Street', 'Food'],
    ['12', 'Green Market', 'Food'],
  ].map(([day, merchant, category]) => ({ timestamp: '2026-12-' + day + 'T12:00:00', merchant, category, amount: 10 }));
  assert.deepEqual(filterTransactions(rows, period, ' MARKET ', 'Food'), [rows[1], rows[4]]);
  assert.equal(filterTransactions(rows, period, '', '').length, summarize(rows, period).count);
  assert.deepEqual(filterTransactions(rows, null, '', ''), rows);
  assert.deepEqual(filterTransactions(rows, period, 'Deli', 'Home'), []);
});

test('presets include today and align the preceding period across leap day', () => {
  const today = '2024-03-11';
  for (const [label, first] of [
    ['Last 7 days', '2024-03-05'],
    ['Last 30 days', '2024-02-11'],
    ['Last 90 days', '2023-12-13'],
    ['This month', '2024-03-01'],
    ['This year', '2024-01-01'],
  ]) {
    const period = periodFor({ label }, today);
    assert.equal(period.start, Date.parse(first));
    assert.equal(period.end, Date.parse(today));
    assert.equal(period.previousStart, period.start - (period.end - period.start + 86400000));
  }
});

test('custom dates include the entire end date and compare adjacent local days across DST', () => {
  const range = { label: 'Custom range', from: '2024-03-10', to: '2024-03-11' };
  const period = periodFor(range, range.to);
  const rows = [
    ['07T23:59:59', 'Outside', 500],
    ['08T00:00:00', 'Previous', 6],
    ['09T23:59:59', 'Previous', 4],
    ['10T00:00:00', 'Food', '3.10'],
    ['11T12:00:00', 'Food', '2.90'],
    ['11T23:59:59', 'Travel', 2],
    ['12T00:00:00', 'Outside', 500],
  ].map(([date, category, amount]) => ({ timestamp: new Date('2024-03-' + date).toISOString(), category, amount }));
  assert.deepEqual(summarize(rows, period), {
    count: 3, spending: 8, change: -0.2,
    categories: [{ name: 'Food', value: 6 }, { name: 'Travel', value: 2 }],
  });
  assert.equal(summarize(rows, periodFor({ label: 'All time' }, range.to)).count, 7);
  assert.equal(summarize(rows.slice(3), period).change, null);
  assert.equal(summarize(rows.slice(0, 3), period).change, null);
  assert.deepEqual(readRange(JSON.stringify(range)), range);
});

test('invalid preferences revert to Last 30 days', () => {
  for (const saved of [null, '{', '{"label":"Custom range","from":"2025-02-30","to":"2025-03-01"}']) {
    assert.equal(readRange(saved).label, 'Last 30 days');
  }
});
