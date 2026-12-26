import React, { useMemo, useState } from "react";
import { Search } from "lucide-react";
import { useAnatomyStore } from "@/stores/anatomyStore";
import { AnatomicalRegionSpec } from "@/schemas/api";

interface SvgHotspot {
  regionId: string;
  label: string;
  cx: number;
  cy: number;
  rx: number;
  ry: number;
}

/** Coordinates inside viewBox 0..220 x 0..420; Front Left on screen = Patient Right! */
const ANTERIOR_HOTSPOTS: SvgHotspot[] = [
  { regionId: "head_scalp", label: "Head & Scalp", cx: 110, cy: 26, rx: 18, ry: 12 },
  { regionId: "forehead", label: "Forehead", cx: 110, cy: 38, rx: 13, ry: 7 },
  { regionId: "eye_right", label: "R Eye", cx: 102, cy: 48, rx: 5, ry: 3 },
  { regionId: "eye_left", label: "L Eye", cx: 118, cy: 48, rx: 5, ry: 3 },
  { regionId: "nose", label: "Nose", cx: 110, cy: 53, rx: 4, ry: 5 },
  { regionId: "mouth", label: "Mouth", cx: 110, cy: 61, rx: 7, ry: 3 },
  { regionId: "jaw", label: "Jaw", cx: 110, cy: 68, rx: 11, ry: 4 },
  { regionId: "throat", label: "Throat", cx: 110, cy: 82, rx: 9, ry: 8 },
  { regionId: "shoulder_right", label: "R Shoulder", cx: 68, cy: 104, rx: 12, ry: 10 },
  { regionId: "shoulder_left", label: "L Shoulder", cx: 152, cy: 104, rx: 12, ry: 10 },
  { regionId: "chest_upper", label: "Upper Chest", cx: 110, cy: 112, rx: 16, ry: 11 },
  { regionId: "chest_right", label: "R Chest", cx: 88, cy: 124, rx: 13, ry: 14 },
  { regionId: "chest_left", label: "L Chest", cx: 132, cy: 124, rx: 13, ry: 14 },
  { regionId: "abdomen_upper", label: "Upper Abdomen", cx: 110, cy: 150, rx: 13, ry: 10 },
  { regionId: "abdomen_upper_right", label: "RUQ Abdomen", cx: 90, cy: 152, rx: 11, ry: 10 },
  { regionId: "abdomen_upper_left", label: "LUQ Abdomen", cx: 130, cy: 152, rx: 11, ry: 10 },
  { regionId: "abdomen_central", label: "Central Abdomen", cx: 110, cy: 173, rx: 14, ry: 11 },
  { regionId: "abdomen_lower", label: "Lower Abdomen", cx: 110, cy: 196, rx: 14, ry: 10 },
  { regionId: "abdomen_lower_right", label: "RLQ Abdomen", cx: 91, cy: 196, rx: 10, ry: 9 },
  { regionId: "abdomen_lower_left", label: "LLQ Abdomen", cx: 129, cy: 196, rx: 10, ry: 9 },
  { regionId: "hip_right", label: "R Hip", cx: 78, cy: 204, rx: 10, ry: 12 },
  { regionId: "hip_left", label: "L Hip", cx: 142, cy: 204, rx: 10, ry: 12 },
  { regionId: "upper_arm_right", label: "R Upper Arm", cx: 56, cy: 136, rx: 9, ry: 20 },
  { regionId: "upper_arm_left", label: "L Upper Arm", cx: 164, cy: 136, rx: 9, ry: 20 },
  { regionId: "elbow_right", label: "R Elbow", cx: 49, cy: 164, rx: 8, ry: 8 },
  { regionId: "elbow_left", label: "L Elbow", cx: 171, cy: 164, rx: 8, ry: 8 },
  { regionId: "forearm_right", label: "R Forearm", cx: 43, cy: 188, rx: 8, ry: 17 },
  { regionId: "forearm_left", label: "L Forearm", cx: 177, cy: 188, rx: 8, ry: 17 },
  { regionId: "wrist_right", label: "R Wrist", cx: 38, cy: 210, rx: 7, ry: 6 },
  { regionId: "wrist_left", label: "L Wrist", cx: 182, cy: 210, rx: 7, ry: 6 },
  { regionId: "hand_right", label: "R Hand", cx: 35, cy: 226, rx: 8, ry: 11 },
  { regionId: "hand_left", label: "L Hand", cx: 185, cy: 226, rx: 8, ry: 11 },
  { regionId: "thigh_right", label: "R Thigh", cx: 88, cy: 252, rx: 14, ry: 28 },
  { regionId: "thigh_left", label: "L Thigh", cx: 132, cy: 252, rx: 14, ry: 28 },
  { regionId: "knee_right", label: "R Knee", cx: 87, cy: 292, rx: 11, ry: 11 },
  { regionId: "knee_left", label: "L Knee", cx: 133, cy: 292, rx: 11, ry: 11 },
  { regionId: "lower_leg_right", label: "R Lower Leg", cx: 85, cy: 336, rx: 11, ry: 28 },
  { regionId: "lower_leg_left", label: "L Lower Leg", cx: 135, cy: 336, rx: 11, ry: 28 },
  { regionId: "ankle_right", label: "R Ankle", cx: 83, cy: 374, rx: 8, ry: 8 },
  { regionId: "ankle_left", label: "L Ankle", cx: 137, cy: 374, rx: 8, ry: 8 },
  { regionId: "foot_right", label: "R Foot", cx: 80, cy: 392, rx: 11, ry: 9 },
  { regionId: "foot_left", label: "L Foot", cx: 140, cy: 392, rx: 11, ry: 9 },
];

const POSTERIOR_HOTSPOTS: SvgHotspot[] = [
  { regionId: "head_scalp", label: "Occipital Scalp", cx: 110, cy: 38, rx: 18, ry: 18 },
  { regionId: "neck_posterior", label: "Back of Neck", cx: 110, cy: 78, rx: 12, ry: 11 },
  { regionId: "back_upper_left", label: "L Upper Back", cx: 90, cy: 122, rx: 15, ry: 18 },
  { regionId: "back_upper_right", label: "R Upper Back", cx: 130, cy: 122, rx: 15, ry: 18 },
  { regionId: "back_middle", label: "Middle Back", cx: 110, cy: 152, rx: 24, ry: 15 },
  { regionId: "flank_left", label: "L Flank", cx: 78, cy: 170, rx: 10, ry: 14 },
  { regionId: "flank_right", label: "R Flank", cx: 142, cy: 170, rx: 10, ry: 14 },
  { regionId: "back_lower", label: "Lower Back", cx: 110, cy: 182, rx: 22, ry: 13 },
  { regionId: "buttock_left", label: "L Buttock", cx: 90, cy: 208, rx: 15, ry: 14 },
  { regionId: "buttock_right", label: "R Buttock", cx: 130, cy: 208, rx: 15, ry: 14 },
];

interface AnatomyFallback2DProps {
  compact?: boolean;
}

/**
 * Accessible 2D SVG Body Map + Keyboard-Navigable Anatomical Region Directory (Sections 18 & 25).
 * Always synchronized with the exact backend region registry & Zustand store.
 */
export const AnatomyFallback2D: React.FC<AnatomyFallback2DProps> = ({ compact = false }) => {
  const [searchTerm, setSearchTerm] = useState("");
  const [viewSide, setViewSide] = useState<"ANTERIOR" | "POSTERIOR">("ANTERIOR");
  const catalog = useAnatomyStore((s) => s.catalog);
  const activeRegionId = useAnatomyStore((s) => s.activeRegionId);
  const selectedRegionIds = useAnatomyStore((s) => s.selectedRegionIds);
  const hoveredRegionId = useAnatomyStore((s) => s.hoveredRegionId);
  const selectRegion = useAnatomyStore((s) => s.selectRegion);
  const setHoveredRegion = useAnatomyStore((s) => s.setHoveredRegion);

  const hotspots = viewSide === "ANTERIOR" ? ANTERIOR_HOTSPOTS : POSTERIOR_HOTSPOTS;

  const filteredRegions: AnatomicalRegionSpec[] = useMemo(() => {
    const list = catalog?.regions ?? [];
    const q = searchTerm.trim().toLowerCase();
    if (!q) return list;
    return list.filter(
      (r) =>
        r.display_name.toLowerCase().includes(q) ||
        r.region_id.toLowerCase().includes(q) ||
        (r.ontology_concept_id ?? "").toLowerCase().includes(q),
    );
  }, [catalog, searchTerm]);

  return (
    <div
      data-testid="anatomy-2d-fallback"
      className={`grid grid-cols-1 gap-3 rounded-2xl border border-[#D9E7EF] bg-[#F5FAFE] p-3 ${
        compact ? "" : "md:grid-cols-12"
      }`}
    >
      {/* Interactive SVG Silhouette */}
      <div className={`${compact ? "" : "md:col-span-6"} flex flex-col items-center rounded-xl bg-white p-3 border border-[#D9E7EF]`}>
        <div className="mb-2 flex w-full items-center justify-between gap-2 text-xs">
          <div className="inline-flex rounded-lg border border-[#D9E7EF] bg-[#F5FAFE] p-0.5">
            <button
              type="button"
              onClick={() => setViewSide("ANTERIOR")}
              className={`rounded-md px-2.5 py-1 text-[11px] font-semibold ${
                viewSide === "ANTERIOR" ? "bg-[#2384B8] text-white" : "text-[#4D6879]"
              }`}
            >
              Front (Anterior)
            </button>
            <button
              type="button"
              onClick={() => setViewSide("POSTERIOR")}
              className={`rounded-md px-2.5 py-1 text-[11px] font-semibold ${
                viewSide === "POSTERIOR" ? "bg-[#2384B8] text-white" : "text-[#4D6879]"
              }`}
            >
              Back (Posterior)
            </button>
          </div>
          <span className="text-[10px] font-medium text-[#4D6879]">
            {viewSide === "ANTERIOR" ? "Screen Left = Patient Right" : "Screen Left = Patient Left"}
          </span>
        </div>

        <svg
          viewBox="0 0 220 420"
          role="img"
          aria-label={`Interactive 2D ${viewSide.toLowerCase()} anatomical body map`}
          className="h-[420px] w-auto select-none"
        >
          {/* Clinical neutral anatomical silhouette backdrop */}
          <g fill="#EBF4FA" stroke="#B7D5E8" strokeWidth="1.5">
            <ellipse cx="110" cy="45" rx="22" ry="27" />
            <rect x="100" y="71" width="20" height="19" rx="6" />
            <path d="M62 94 Q110 86 158 94 L189 224 L173 228 L150 132 L146 212 L149 384 L128 398 L112 228 L108 228 L92 398 L71 384 L74 212 L70 132 L47 228 L31 224 Z" />
          </g>

          <text x="16" y="34" fontSize="9" fill="#4D6879" fontWeight="700">
            {viewSide === "ANTERIOR" ? "R" : "L"}
          </text>
          <text x="196" y="34" fontSize="9" fill="#4D6879" fontWeight="700">
            {viewSide === "ANTERIOR" ? "L" : "R"}
          </text>

          {hotspots.map((spot) => {
            const isSel = spot.regionId === activeRegionId || selectedRegionIds.includes(spot.regionId);
            const isHov = spot.regionId === hoveredRegionId;
            return (
              <ellipse
                key={spot.regionId}
                cx={spot.cx}
                cy={spot.cy}
                rx={spot.rx}
                ry={spot.ry}
                role="button"
                tabIndex={0}
                aria-label={`Select ${spot.label}`}
                data-testid={`svg-region-${spot.regionId}`}
                fill={isSel ? "rgba(35,132,184,0.58)" : isHov ? "rgba(101,182,223,0.45)" : "rgba(35,132,184,0.12)"}
                stroke={isSel ? "#173C55" : "#4A9AC8"}
                strokeWidth={isSel ? 2 : 1}
                className="cursor-pointer outline-none"
                onMouseEnter={() => setHoveredRegion(spot.regionId)}
                onMouseLeave={() => setHoveredRegion(null)}
                onClick={(ev) => selectRegion(spot.regionId, ev.shiftKey, null)}
                onKeyDown={(ev) => {
                  if (ev.key === "Enter" || ev.key === " ") {
                    ev.preventDefault();
                    selectRegion(spot.regionId, ev.shiftKey, null);
                  }
                }}
              />
            );
          })}
        </svg>
      </div>

      {/* Keyboard Searchable Anatomical Region Index (includes documented unsupported targets) */}
      <div className={`${compact ? "" : "md:col-span-6"} flex flex-col rounded-xl bg-white p-3 border border-[#D9E7EF]`}>
        <label className="relative mb-2 block">
          <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-[#4D6879]" />
          <input
            type="search"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search regions (e.g., Left Knee, Epigastric, Nail Bed)..."
            data-testid="anatomy-region-search"
            className="w-full rounded-xl border border-[#D9E7EF] bg-[#F5FAFE] py-2 pl-8 pr-3 text-xs text-[#173C55]"
          />
        </label>

        <div className="max-h-[380px] overflow-y-auto space-y-1 pr-1" role="listbox" aria-label="Anatomical region list">
          {filteredRegions.map((reg) => {
            const isSel = reg.region_id === activeRegionId || selectedRegionIds.includes(reg.region_id);
            return (
              <button
                key={reg.region_id}
                type="button"
                data-testid={`region-dir-${reg.region_id}`}
                onClick={(ev) => selectRegion(reg.region_id, ev.shiftKey, null)}
                onMouseEnter={() => setHoveredRegion(reg.region_id)}
                onMouseLeave={() => setHoveredRegion(null)}
                className={`w-full rounded-lg border px-2.5 py-2 text-left text-xs transition ${
                  isSel
                    ? "border-[#2384B8] bg-[#E8F4FC] text-[#173C55] font-semibold"
                    : "border-[#E6EFF5] bg-white hover:bg-[#F5FAFE] text-[#203B4C]"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span>{reg.display_name}</span>
                  <span
                    className={`rounded px-1.5 py-0.5 text-[9px] font-bold ${
                      reg.backend_mapping_status === "UNSUPPORTED"
                        ? "bg-slate-200 text-slate-700"
                        : "bg-[#ECF7F3] text-[#276E57]"
                    }`}
                  >
                    {reg.laterality}
                  </span>
                </div>
                <div className="mt-0.5 text-[10px] text-[#4D6879]">
                  {reg.ontology_concept_id} · {reg.anatomical_system.replace(/_/g, " ")}
                </div>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
};
