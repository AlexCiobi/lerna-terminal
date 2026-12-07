import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { Device } from "./device/Device";
import { PhoneApp } from "./app/PhoneApp";
import { Voices } from "./voices/Voices";
import { Model3D } from "./model/Model3D";
import "./styles.css";
import "./app/app.css";
import { installOfflineFallback } from "./api";

// the public sites each open one page, whatever the path
const entry = import.meta.env.VITE_ENTRY as string | undefined;
const path = entry ? `/${entry}` : location.pathname;
if (path.startsWith("/app")) installOfflineFallback();
const page = path.startsWith("/app") ? <PhoneApp /> : path.startsWith("/voices") ? <Voices /> : path.startsWith("/model") ? <Model3D /> : <Device />;

createRoot(document.getElementById("root")!).render(<StrictMode>{page}</StrictMode>);
