import { NavLink, Route, Routes } from "react-router-dom";
import { AddressRiskPage } from "./AddressRiskPage";
import { EarthquakeMap } from "./EarthquakeMap";
import { CountyRiskMapPage } from "./CountyRiskMapPage";

function Nav() {
  return (
    <nav className="nav">
      <NavLink to="/" className="nav-logo" end>
        TerrainRisk
      </NavLink>
      <div className="nav-links">
        <NavLink to="/" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`} end>
          Address Risk
        </NavLink>
        <NavLink to="/earthquake" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
          Earthquake
        </NavLink>
        <NavLink to="/county-risk" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
          County Map
        </NavLink>
      </div>
    </nav>
  );
}

function App() {
  return (
    <div className="app-shell">
      <Nav />
      <main className="app-main">
        <Routes>
          <Route path="/" element={<div style={{ flex: 1, minHeight: 0, display: "flex", flexDirection: "column" }}><AddressRiskPage /></div>} />
          <Route path="/earthquake" element={<div style={{ flex: 1, minHeight: 0, display: "flex", flexDirection: "column" }}><EarthquakeMap /></div>} />
          <Route path="/county-risk" element={<div style={{ flex: 1, minHeight: 0, display: "flex", flexDirection: "column" }}><CountyRiskMapPage /></div>} />
        </Routes>
      </main>
    </div>
  );
}

export default App;
