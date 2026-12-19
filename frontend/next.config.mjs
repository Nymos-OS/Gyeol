/** @type {import('next').NextConfig} */
const basePath = process.env.NEXT_PUBLIC_BASE_PATH || "";

export default {
  // 화면은 전부 미리 만든 정적 페이지다. 서버 쪽 코드는 방문 기록 API(app/api)뿐이라 Vercel 무료 플랜으로 충분하다.
  basePath,
  images: { unoptimized: true },
  webpack: (config) => {
    // transformers.js 의 Node 전용 의존성은 브라우저 번들에서 뺀다
    config.resolve.alias = { ...config.resolve.alias, sharp$: false, "onnxruntime-node$": false };
    return config;
  },
};
