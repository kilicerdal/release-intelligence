import { Top } from "../release";
import { SourceReview } from "./SourceReview";
import "./source.css";

export const metadata = {
  title: "Public pull request · Release Intelligence",
  description:
    "Review the files and hosted workflow metadata of a public pull request, including the evidence still needed for a release assessment.",
};

export default function SourcePage() {
  return (
    <>
      <Top queue />
      <SourceReview />
    </>
  );
}
