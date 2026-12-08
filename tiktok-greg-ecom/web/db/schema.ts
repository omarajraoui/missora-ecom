import { sqliteTable, text, uniqueIndex } from 'drizzle-orm/sqlite-core';

export const products = sqliteTable('products', {
  id: text('id').primaryKey(),
  userId: text('user_id').notNull(),
  externalKey: text('external_key').notNull(),
  payload: text('payload', { mode: 'json' }).notNull(),
  updatedAt: text('updated_at').notNull(),
}, table => [uniqueIndex('products_user_key').on(table.userId, table.externalKey)]);

export const runs = sqliteTable('pipeline_runs', {
  id: text('id').primaryKey(),
  userId: text('user_id').notNull(),
  activeKey: text('active_key').unique(),
  status: text('status').notNull(),
  startedAt: text('started_at').notNull(),
  finishedAt: text('finished_at'),
  report: text('report', { mode: 'json' }).notNull(),
});

export const workspaces = sqliteTable('workspaces', {
  userId: text('user_id').primaryKey(),
  createdAt: text('created_at').notNull(),
});
