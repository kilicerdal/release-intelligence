import { ArrowRight, BookOpen } from "lucide-react";
import { Top } from "./release";

export const metadata = { title: "Page not found · Release Intelligence" };

export default function NotFound() {
  return (
    <>
      <Top queue />
      <main className="workspaceNotice">
        <section>
          <small>Error 404</small>
          <h1>Page not found</h1>
          <p>Check the address or open a saved run from the review queue.</p>
          <div>
            <a className="solidButton" href="/reviews">
              Open review queue <ArrowRight />
            </a>
            <a href="/lab">
              <BookOpen /> Evidence lab
            </a>
          </div>
        </section>
      </main>
    </>
  );
}
