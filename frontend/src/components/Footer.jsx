import { GITHUB_URL } from "../config.js";

export default function Footer() {
  return (
    <footer className="py-8 text-center font-mono text-sm text-slate-500">
      Powered by AWS Bedrock &amp; LangChain · Built with React ·{" "}
      <a href={GITHUB_URL} target="_blank" rel="noopener noreferrer" className="underline hover:text-slate-800">
        GitHub repository
      </a>
    </footer>
  );
}
