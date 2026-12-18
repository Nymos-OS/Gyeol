/** @type {import('next').NextConfig} */
const basePath = process.env.NEXT_PUBLIC_BASE_PATH || "";

export default {
  // 서버 없이 정적 파일만으로 배포한다 (Vercel, GitHub Pages 어디든)
  output: "export",
  basePath,
  images: { unoptimized: true },
  webpack: (config) => {
    // transformers.js 의 Node 전용 의존성은 브라우저 번들에서 뺀다
    config.resolve.alias = { ...config.resolve.alias, sharp$: false, "onnxruntime-node$": false };
    return config;
  },
};
