import { Top } from "../release";
import { WebKitStory } from "../proof/WebKitStory";
import "../proof/proof.css";
export const metadata = {
  title: "WebKit timing investigation · Release Intelligence",
};
export default function Page() {
  return (
    <>
      <Top queue />
      <WebKitStory />
    </>
  );
}
