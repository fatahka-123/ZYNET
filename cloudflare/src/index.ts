/**
 * Zynet on Cloudflare.
 * Every request goes to a single container running the full platform (see ../Dockerfile.render).
 * Secrets the app needs (Django secret key, M-Pesa callback token) are generated once and kept in
 * this Durable Object's storage, so nothing has to be pasted into the dashboard to get started.
 * Real keys (Daraja, SMS, email, database...) can be added later as Worker secrets; any secret whose
 * name is in PASS_THROUGH is handed to the container as an environment variable.
 */
import { Container, getContainer } from "@cloudflare/containers";

interface Env {
  ZYNET_APP: DurableObjectNamespace<ZynetApp>;
  DEMO_DATA?: string;
  [key: string]: unknown;
}

// Optional Worker secrets/vars forwarded to the app when set (names match backend/.env.example).
const PASS_THROUGH = [
  "DJANGO_ALLOWED_HOSTS", "DJANGO_CSRF_TRUSTED_ORIGINS", "REDIS_URL",
  "DATABASE_NAME", "DATABASE_USER", "DATABASE_PASSWORD", "DATABASE_HOST", "DATABASE_PORT",
  "MPESA_CONSUMER_KEY", "MPESA_CONSUMER_SECRET", "MPESA_SHORTCODE", "MPESA_PASSKEY", "MPESA_ENV",
  "SMS_API_KEY", "SMS_USERNAME", "SMS_SENDER_ID",
  "EMAIL_HOST", "EMAIL_PORT", "EMAIL_HOST_USER", "EMAIL_HOST_PASSWORD", "DEFAULT_FROM_EMAIL",
  "PAYSTACK_SECRET_KEY", "BANK_WEBHOOK_SECRET", "WHATSAPP_TOKEN", "ANTHROPIC_API_KEY",
];

function randomSecret(bytes = 48): string {
  const b = new Uint8Array(bytes);
  crypto.getRandomValues(b);
  return btoa(String.fromCharCode(...b)).replace(/[+/=]/g, (c) => ({ "+": "-", "/": "_", "=": "" })[c]!);
}

export class ZynetApp extends Container<Env> {
  defaultPort = 10000; // deploy/render-start.sh serves the website on $PORT (default 10000)
  sleepAfter = "20m"; // sleeps when nobody is using it; the next visit wakes it (about 30-60 s)

  constructor(ctx: DurableObjectState<{}>, env: Env) {
    super(ctx, env);
    ctx.blockConcurrencyWhile(async () => {
      let secrets = await ctx.storage.get<Record<string, string>>("secrets");
      if (!secrets) {
        secrets = { DJANGO_SECRET_KEY: randomSecret(), MPESA_CALLBACK_TOKEN: randomSecret(24) };
        await ctx.storage.put("secrets", secrets);
      }
      const vars: Record<string, string> = {
        ...secrets,
        PORT: "10000",
        DJANGO_SSL_REDIRECT: "false", // Cloudflare serves HTTPS; Django is only reached inside the container
        DJANGO_ALLOWED_HOSTS: "127.0.0.1,localhost,.workers.dev",
        DEMO_DATA: env.DEMO_DATA ?? "1",
      };
      for (const name of PASS_THROUGH) {
        const v = env[name];
        if (typeof v === "string" && v) vars[name] = v;
      }
      this.envVars = vars;
    });
  }
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    return getContainer(env.ZYNET_APP).fetch(request);
  },
} satisfies ExportedHandler<Env>;
