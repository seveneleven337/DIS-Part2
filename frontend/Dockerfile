FROM node:24-alpine

WORKDIR /app

# Install dependencies using the existing lockfile
COPY package.json package-lock.json ./
RUN npm ci

# Copy application source and build configuration
COPY src ./src
COPY public ./public
COPY vite.config.ts tsconfig.json ./

# Build the production application
RUN npm run build

# Configure the production server
ENV NODE_ENV=production
ENV HOST=0.0.0.0
ENV PORT=3000
ENV NITRO_HOST=0.0.0.0
ENV NITRO_PORT=3000

EXPOSE 3000

CMD ["node", ".output/server/index.mjs"]
