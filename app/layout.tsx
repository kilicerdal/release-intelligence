import "@fontsource-variable/inter";
import "./style.css";
import "./workspace.css";

// Set the palette before the first paint. Private browsing can block storage.
const themeScript = `try {
  if (localStorage.getItem("ri:theme") === "dark") document.documentElement.dataset.theme = "dark";
} catch {}`;

export const metadata = {
  title: "Release Intelligence",
  description:
    "Know what changed. Know what was tested. Know what risk remains.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" data-theme="light" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
