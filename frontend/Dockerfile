<<<<<<< HEAD
FROM --platform=linux/amd64 node:20-alpine AS build
=======
FROM node:20-alpine AS build
>>>>>>> 52ed8a37d166cf4cd1f29b255007e8714d4b18e5

WORKDIR /app

COPY package*.json ./

RUN npm ci

COPY . .

ARG VITE_API_BASE_URL=http://localhost:8000
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL

RUN npm run build


<<<<<<< HEAD
FROM --platform=linux/amd64 nginx:1.27-alpine
=======
FROM nginx:1.27-alpine
>>>>>>> 52ed8a37d166cf4cd1f29b255007e8714d4b18e5

COPY --from=build /app/dist /usr/share/nginx/html

COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]