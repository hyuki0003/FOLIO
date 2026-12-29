import { readFileSync } from 'node:fs';
import { DatabaseSync } from 'node:sqlite';

// Only the local preview loads the migration. Production uses the D1 binding.
export function createLocalDB(path) {
  const db = new DatabaseSync(path);
  db.exec(readFileSync(new URL('./drizzle/0000_reviews.sql', import.meta.url), 'utf8'));
  const columns = db.prepare('PRAGMA table_info(reviews)').all();
  if (!columns.some(column => column.name === 'anchor_details')) {
    db.exec(readFileSync(new URL('./drizzle/0001_anchor_details.sql', import.meta.url), 'utf8'));
  }
  return {
    prepare(sql) {
      const stmt = db.prepare(sql);
      return {
        bind(...values) {
          return {
            async first() { return stmt.get(...values) ?? null; },
            async all() { return { success: true, results: stmt.all(...values) }; },
          };
        },
      };
    },
    close() { db.close(); },
  };
}
