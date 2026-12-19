# --- Dependencies Stage ---
FROM node:20-alpine AS deps

WORKDIR /app

COPY package*.json ./
RUN npm ci

# --- Build Stage ---
FROM node:20-alpine AS builder

WORKDIR /app

COPY --from=deps /app/node_modules ./node_modules
COPY . .

RUN npm run build

# --- Production Runner ---
FROM node:20-alpine AS runner

WORKDIR /app

ENV NODE_ENV=production

COPY --from=builder /app/public ./public
COPY --from=builder /app/.next ./.next
COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/package.json ./package.json

# Allow Next.js to maintain its runtime cache
RUN mkdir -p /app/.next/cache \
    && chown -R node:node /app/.next/cache

USER node

EXPOSE 3000

CMD ["npm", "run", "start"]