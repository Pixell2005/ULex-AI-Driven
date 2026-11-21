import {createRoot} from "react-dom/client";
import ResultExperience from "../src/components/ResultExperience";
import {richFixture} from "./semantic-why-fixtures";
import "../src/index.css";
createRoot(document.getElementById("root")!).render(<ResultExperience data={richFixture(Number(new URLSearchParams(location.search).get('score') ?? 40))} onNavigate={()=>{}}/>);
