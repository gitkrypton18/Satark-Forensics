FROM node:22-alpine AS build
WORKDIR /app
# Next.js bakes the /api rewrite target into the build, so the backend address is a build argument.
ARG APP_BACKEND_URL=http://backend:8000
ENV APP_BACKEND_URL=${APP_BACKEND_URL}
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:22-alpine
WORKDIR /app
ENV NODE_ENV=production
COPY --from=build /app ./
EXPOSE 3000
CMD ["npm", "run", "start"]
