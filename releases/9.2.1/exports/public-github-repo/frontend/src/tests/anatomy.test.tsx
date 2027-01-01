import { describe, expect, it, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import {
  ANATOMY_CAMERA_PRESETS,
  PATIENT_SURFACE_GLB_BY_LOD,
  formatReadableStructure,
  getViewerLateralityCaption,
  inferRegionFromFmaStructure,
  meshNameToRegionId,
} from "@/features/anatomy/regionRegistry";
import { useAnatomyStore } from "@/stores/anatomyStore";
import { AnatomyFallback2D } from "@/features/anatomy/AnatomyFallback2D";
import { SymptomLocalizationPanel } from "@/features/anatomy/SymptomLocalizationPanel";

describe("SympAkin V6.0-B Anatomy Frontend Verification", () => {
  beforeEach(() => {
    useAnatomyStore.setState({
      activeLayers: { surface: true, skeletal: false, muscular: false, organs: false },
      layerOpacity: { surface: 1.0, skeletal: 0.92, muscular: 0.85, organs: 0.92 },
      cameraPreset: "FRONT",
      activeRegionId: null,
      selectedRegionIds: [],
      selectedStructureId: null,
      symptomType: "pain",
      presenceStatus: "PRESENT",
      severity: 5,
      spatialObservations: [],
      lastDoctorCue: null,
    });
  });

  it("maps glTF mesh names, FMA structures, LOD assets, and anatomical laterality accurately", () => {
    expect(meshNameToRegionId("region_knee_left")).toBe("knee_left");
    expect(meshNameToRegionId("garment_shorts")).toBeNull();
    expect(inferRegionFromFmaStructure("bone_FMA24475_left_femur")).toBe("thigh_left");
    expect(inferRegionFromFmaStructure("organ_FMA7197_liver")).toBe("abdomen_upper_right");
    expect(formatReadableStructure("organ_FMA7274_wall_of_heart")).toBe("Wall Of Heart");
    expect(ANATOMY_CAMERA_PRESETS.LEFT.position[0]).toBeGreaterThan(0);
    expect(ANATOMY_CAMERA_PRESETS.RIGHT.position[0]).toBeLessThan(0);
    expect(getViewerLateralityCaption("FRONT")).toContain("Viewer's Left = Patient Right");
    expect(getViewerLateralityCaption("BACK")).toContain("Left on screen = Patient Left");
    expect(inferRegionFromFmaStructure("organ_FMA7131_esophagus")).toBeNull();
    const store = useAnatomyStore.getState();
    store.selectRegion("chest_left");
    store.selectRegion(null, false, "organ_FMA7131_esophagus");
    expect(useAnatomyStore.getState().selectedRegionIds).toEqual([]);
    expect(useAnatomyStore.getState().activeRegionId).toBeNull();
    expect(PATIENT_SURFACE_GLB_BY_LOD[0]).toContain("patient_surface.glb");
    expect(PATIENT_SURFACE_GLB_BY_LOD[2]).toContain("patient_surface_lod2.glb");
  });

  it("manages anatomical layers, translucency, opacity bounds, and multi-region selection cleanly", () => {
    const store = useAnatomyStore.getState();
    store.toggleLayer("skeletal");
    expect(useAnatomyStore.getState().activeLayers.skeletal).toBe(true);
    expect(useAnatomyStore.getState().layerOpacity.surface).toBeLessThan(0.5);

    store.setLayerOpacity("skeletal", 2.5);
    expect(useAnatomyStore.getState().layerOpacity.skeletal).toBe(1.0);

    store.selectRegion("knee_left", false);
    store.selectRegion("shoulder_right", true);
    expect(useAnatomyStore.getState().selectedRegionIds).toEqual(["knee_left", "shoulder_right"]);
    expect(useAnatomyStore.getState().activeRegionId).toBe("shoulder_right");
  });

  it("renders accessible 2D SVG hotspots & region directory with unsupported region disclosure", () => {
    useAnatomyStore.getState().setCatalog({
      region_count: 2,
      supported_count: 1,
      partial_count: 0,
      unsupported_count: 1,
      supported_symptom_types: ["pain", "swelling"],
      layers: {},
      ontology_provenance: "UBERON",
      regions: [
        {
          region_id: "knee_left",
          display_name: "Left Knee",
          anatomical_system: "lower_limb",
          mesh_node_ids: ["region_knee_left"],
          laterality: "LEFT",
          surface_orientation: "ANTERIOR",
          ontology_source: "UBERON",
          ontology_concept_id: "UBERON:0001465",
          ontology_label: "knee",
          mapping_type: "EXACT",
          supported_symptom_types: ["pain"],
          ddxplus_location_tokens: { LEFT: "V_93" },
          backend_mapping_status: "SUPPORTED",
          source_provenance: "UBERON",
          review_status: "VERIFIED",
          camera_focus: [0.14, 0.48, 0.04],
        },
        {
          region_id: "nail_bed_left",
          display_name: "Left Nail Bed (Unsupported Granular Sub-Region)",
          anatomical_system: "integumentary",
          mesh_node_ids: [],
          laterality: "LEFT",
          surface_orientation: "ANTERIOR",
          ontology_source: "UBERON",
          ontology_concept_id: "UBERON:0005278",
          ontology_label: "nail bed of finger",
          mapping_type: "UNSUPPORTED",
          supported_symptom_types: ["other"],
          ddxplus_location_tokens: {},
          backend_mapping_status: "UNSUPPORTED",
          source_provenance: "UBERON",
          review_status: "UNSUPPORTED_PRESERVED",
          camera_focus: [0.31, 0.7, 0.08],
        },
      ],
    });

    render(
      <div>
        <AnatomyFallback2D />
        <SymptomLocalizationPanel sessionActive={true} onSubmitObservation={() => {}} />
      </div>,
    );

    const search = screen.getByTestId("anatomy-region-search");
    fireEvent.change(search, { target: { value: "Nail Bed" } });
    fireEvent.click(screen.getByTestId("region-dir-nail_bed_left"));
    expect(useAnatomyStore.getState().activeRegionId).toBe("nail_bed_left");
    expect(screen.getByTestId("selected-region-status").textContent).toBe("UNSUPPORTED");
    expect(screen.getByText(/does not map to a validated DDXPlus/i)).toBeTruthy();

    fireEvent.click(screen.getByTestId("svg-region-knee_left"));
    expect(useAnatomyStore.getState().activeRegionId).toBe("knee_left");
    expect(screen.getByTestId("selected-region-status").textContent).toBe("SUPPORTED");
  });
});
