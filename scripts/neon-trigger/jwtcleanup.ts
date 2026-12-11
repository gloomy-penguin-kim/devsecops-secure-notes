import { Hono } from 'hono';
import { attachDatabasePool } from '@neon/functions';
import { Pool } from 'pg';

// Neon injects DATABASE_URL for the linked project branch.
const databaseUrl = process.env.DATABASE_URL;

if (!databaseUrl) {
  throw new Error('DATABASE_URL is required');
}

// Explicitly enforce TLS certificate and hostname verification.
const connectionUrl = new URL(databaseUrl);
connectionUrl.searchParams.set('sslmode', 'verify-full');

const pool = new Pool({
  connectionString: connectionUrl.toString(),
  max: 2,
});

attachDatabasePool(pool);

const app = new Hono();

// Scheduled Neon Function Triggers POST to this route.
// Neon strips client-supplied X-Neon-* headers, so this header indicates
// a genuine Neon trigger invocation, per the Neon documentation.
app.post('/', async (c) => {
  if (!c.req.header('x-neon-trigger-invocation-id')) {
    return c.json({ error: 'Not a scheduled trigger invocation' }, 401);
  }

  let scheduledAt: string;
  try {
    const body = await c.req.json<{ data?: { scheduled_at?: string } }>();
    scheduledAt = body?.data?.scheduled_at ?? '';
    if (!scheduledAt) {
      return c.json({ error: 'Missing scheduled_at' }, 400);
    }
  } catch {
    return c.json({ error: 'Invalid JSON body' }, 400);
  }

  try {
    // DELETE is idempotent: a retried invocation can safely run again.
    // Assumes revoked_tokens.expires_at exists in the linked Neon branch.
    const result = await pool.query(
      "DELETE FROM public.revoked_tokens WHERE expires_at <= NOW() - interval '1 week' "
    );
    const deleted = result.rowCount ?? 0;
    console.log(JSON.stringify({ event: 'jwt_revocation_cleanup', scheduled_at: scheduledAt, deleted }));
    return c.json({ ok: true, scheduled_at: scheduledAt, deleted });
  } catch (error) {
    console.error('JWT revocation cleanup failed', error);
    return c.json({ error: 'Cleanup failed' }, 500);
  }
});

export default app;
