import "./globals.css";

import type { Metadata } from "next";
import { Analytics } from "@vercel/analytics/next";

const description = "보고 싶은 분위기를 문장으로 적으면 어울리는 영화를 찾아드려요.";

export const metadata: Metadata = {
  metadataBase: new URL(process.env.NEXT_PUBLIC_SITE_URL ?? "https://gyeol-cinema.vercel.app"),
  title: "결 · 분위기로 영화 찾기",
  description,
  // 카카오톡·디스코드·슬랙 등에 링크를 붙였을 때 뜨는 미리보기 카드
  openGraph: {
    title: "결 · 분위기로 영화 찾기",
    description,
    siteName: "결 (gyeol)",
    locale: "ko_KR",
    type: "website",
    images: [{ url: "/og.png", width: 1200, height: 630, alt: "결 · 오늘은 어떤 분위기의 영화가 보고 싶나요?" }],
  },
  twitter: { card: "summary_large_image", images: ["/og.png"] },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <head>
        <link
          rel="stylesheet"
          href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css"
        />
      </head>
      <body>
        {children}
        <Analytics />
      </body>
    </html>
  );
}
