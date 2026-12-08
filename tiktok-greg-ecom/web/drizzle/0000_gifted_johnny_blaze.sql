CREATE TABLE `products` (
	`id` text PRIMARY KEY NOT NULL,
	`user_id` text NOT NULL,
	`external_key` text NOT NULL,
	`payload` text NOT NULL,
	`updated_at` text NOT NULL
);
--> statement-breakpoint
CREATE UNIQUE INDEX `products_user_key` ON `products` (`user_id`,`external_key`);--> statement-breakpoint
CREATE TABLE `pipeline_runs` (
	`id` text PRIMARY KEY NOT NULL,
	`user_id` text NOT NULL,
	`active_key` text,
	`status` text NOT NULL,
	`started_at` text NOT NULL,
	`finished_at` text,
	`report` text NOT NULL
);
--> statement-breakpoint
CREATE UNIQUE INDEX `pipeline_runs_active_key_unique` ON `pipeline_runs` (`active_key`);--> statement-breakpoint
CREATE TABLE `workspaces` (
	`user_id` text PRIMARY KEY NOT NULL,
	`created_at` text NOT NULL
);
