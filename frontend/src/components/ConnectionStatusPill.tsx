import React from "react";
import { Link } from "react-router-dom";
import { Cloud, HardDrive, Loader2, Plug, ShieldAlert, WifiOff } from "lucide-react";
import { ConnectionState, useConnectionStore } from "@/services/connection/connectionManager";

const LABEL_MAP: Record<ConnectionState, { text: string; tone: string }> = {
  INITIALIZING: { text: "Connecting…", tone: "bg-[#E1EFF8] text-[#176188] border-[#65B6DF]/50" },
  CLOUD_AVAILABLE: { text: "Online Demo", tone: "bg-[#E1EFF8] text-[#176188] border-[#65B6DF]/50" },
  CLOUD_WAKING: { text: "Connecting…", tone: "bg-[#FEF7E6] text-[#8A5E14] border-[#F0CE86]" },
  CLOUD_UNAVAILABLE: { text: "Offline / Unavailable", tone: "bg-[#FEF3F2] text-[#912018] border-[#FECDCA]" },
  LOCAL_NOT_INSTALLED: { text: "Local Engine Not Detected", tone: "bg-[#F4F7F9] text-[#516575] border-[#DCE8F0]" },
  LOCAL_NOT_RUNNING: { text: "Local Engine Not Detected", tone: "bg-[#F4F7F9] text-[#516575] border-[#DCE8F0]" },
  LOCAL_DISCOVERED: { text: "Pairing Required", tone: "bg-[#FEF7E6] text-[#8A5E14] border-[#F0CE86]" },
  LOCAL_PAIRING_REQUIRED: { text: "Pairing Required", tone: "bg-[#FEF7E6] text-[#8A5E14] border-[#F0CE86]" },
  LOCAL_PAIRING: { text: "Connecting…", tone: "bg-[#E1EFF8] text-[#176188] border-[#65B6DF]/50" },
  LOCAL_CONNECTED: { text: "Local Engine Connected", tone: "bg-[#ECFDF3] text-[#1E6B52] border-[#A6F4C5]" },
  LOCAL_VERSION_MISMATCH: { text: "Update Required", tone: "bg-[#FEF3F2] text-[#912018] border-[#FECDCA]" },
  LOCAL_CAPABILITY_LIMITED: { text: "Limited Capabilities", tone: "bg-[#FEF7E6] text-[#8A5E14] border-[#F0CE86]" },
  LOCAL_DISCONNECTED: { text: "Local Engine Disconnected", tone: "bg-[#FEF3F2] text-[#912018] border-[#FECDCA]" },
  OFFLINE_READY: { text: "Offline Mode", tone: "bg-[#ECFDF3] text-[#1E6B52] border-[#A6F4C5]" },
  OFFLINE_ACTIVE: { text: "Offline Mode", tone: "bg-[#ECFDF3] text-[#1E6B52] border-[#A6F4C5]" },
  ERROR: { text: "Connection Error", tone: "bg-[#FEF3F2] text-[#912018] border-[#FECDCA]" },
};

export const ConnectionStatusPill: React.FC = () => {
  const connectionState = useConnectionStore((s) => s.connectionState);
  const meta = LABEL_MAP[connectionState];

  const Icon =
    connectionState === "CLOUD_WAKING" || connectionState === "INITIALIZING" || connectionState === "LOCAL_PAIRING"
      ? Loader2
      : connectionState === "CLOUD_AVAILABLE"
        ? Cloud
        : connectionState === "OFFLINE_ACTIVE" || connectionState === "OFFLINE_READY"
          ? HardDrive
          : connectionState === "LOCAL_CONNECTED"
            ? Plug
            : connectionState === "CLOUD_UNAVAILABLE" || connectionState === "LOCAL_DISCONNECTED"
              ? WifiOff
              : ShieldAlert;

  return (
    <Link
      to="/connect"
      data-testid="connection-status-pill"
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-semibold transition hover:opacity-90 ${meta.tone}`}
      title="View or change SympAkin operating mode and connection"
    >
      <Icon
        className={`h-3.5 w-3.5 shrink-0 ${Icon === Loader2 ? "animate-spin" : ""}`}
        aria-hidden="true"
      />
      <span>{meta.text}</span>
    </Link>
  );
};
