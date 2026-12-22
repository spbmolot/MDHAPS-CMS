import 'server-only';
import Redis from 'ioredis';
import { revalidateTag, revalidatePath } from 'next/cache';

let redis: Redis | null = null;
let isListening = false;

export function getRedis(): Redis {
  if (!redis) {
    redis = new Redis(process.env.REDIS_URL || 'redis://localhost:6379');
  }
  return redis;
}

/**
 * Start Redis Pub/Sub listener for cache revalidation
 *
 * This should be called once when the app starts.
 * Best place: instrumentation.ts or in a route handler
 */
export async function startRevalidationListener() {
  if (isListening) {
    console.log('⚠️  Revalidation listener already running');
    return;
  }

  const subscriber = new Redis(process.env.REDIS_URL || 'redis://localhost:6379');

  try {
    await subscriber.subscribe('cms:revalidate:tag', 'cms:revalidate:path', 'cms:revalidate:all');

    isListening = true;
    console.log('✅ Revalidation listener started');

    subscriber.on('message', async (channel, message) => {
      try {
        const data = JSON.parse(message);

        switch (channel) {
          case 'cms:revalidate:tag':
            console.log(`🔄 Revalidating tag: ${data.tag}`);
            revalidateTag(data.tag, { expire: 0 });
            break;

          case 'cms:revalidate:path':
            console.log(`🔄 Revalidating path: ${data.path}`);
            revalidatePath(data.path);
            break;

          case 'cms:revalidate:all':
            console.log('🔄 Revalidating all cache');
            // Full revalidation - implement based on needs
            revalidatePath('/', 'layout');
            break;

          default:
            console.warn(`Unknown revalidation channel: ${channel}`);
        }
      } catch (error) {
        console.error('❌ Revalidation error:', error);
      }
    });

    subscriber.on('error', (error) => {
      console.error('❌ Redis subscriber error:', error);
      isListening = false;
    });

    subscriber.on('close', () => {
      console.log('⚠️  Redis subscriber closed');
      isListening = false;
    });
  } catch (error) {
    console.error('❌ Failed to start revalidation listener:', error);
    throw error;
  }
}

/**
 * Manual revalidation helper
 */
export async function triggerRevalidation(type: 'tag' | 'path' | 'all', value?: string) {
  const redis = getRedis();

  const channel = `cms:revalidate:${type}`;
  const message = JSON.stringify({
    [type === 'tag' ? 'tag' : 'path']: value,
    timestamp: new Date().toISOString(),
  });

  await redis.publish(channel, message);
}
