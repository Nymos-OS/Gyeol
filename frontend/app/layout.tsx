import "./globals.css";

export const metadata = {
  title: "cinemood · 분위기로 영화 찾기",
  description: "보고 싶은 분위기를 문장으로 적으면 어울리는 영화를 찾아드려요.",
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
      <body>{children}</body>
    </html>
  );
}
