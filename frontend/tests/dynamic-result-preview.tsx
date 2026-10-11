import { createRoot } from "react-dom/client";
import ResultExperience from "../src/components/ResultExperience";
import { resultFixture } from "./dynamic-result-fixtures";
import "../src/index.css";
const params=new URLSearchParams(location.search);
createRoot(document.getElementById("root")!).render(<ResultExperience data={resultFixture(Number(params.get("score") ?? 40), params.get("skill") ?? "reading", params.has("long"))} onNavigate={() => {}} />);
