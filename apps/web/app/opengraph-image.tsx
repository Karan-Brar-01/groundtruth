import {ImageResponse} from "next/og";

export const alt = "GROUNDTRUTH — Evidence Intelligence";
export const size = {width: 1200, height: 630};
export const contentType = "image/png";

export default function OpenGraphImage() {
  return new ImageResponse(
    <div
      style={{
        width: "100%",
        height: "100%",
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        padding: "72px",
        color: "#173d33",
        background: "#f4f2eb",
        fontFamily: "sans-serif",
      }}
    >
      <div style={{display: "flex", alignItems: "center", gap: 18, fontSize: 24, fontWeight: 800, letterSpacing: 4}}>
        <div style={{display: "flex", width: 24, height: 24, borderRadius: 12, background: "#d06d46"}} />
        <div style={{display: "flex"}}>GROUNDTRUTH</div>
      </div>
      <div style={{display: "flex", flexDirection: "column"}}>
        <div style={{display: "flex", fontSize: 78, lineHeight: 1.02}}>Where the record</div>
        <div style={{display: "flex", fontSize: 78, lineHeight: 1.02}}>and reality diverge.</div>
        <div style={{display: "flex", marginTop: 28, color: "#66736c", fontSize: 24}}>
          Explainable evidence intelligence for public-works review.
        </div>
      </div>
      <div style={{display: "flex", justifyContent: "space-between", color: "#66736c", fontSize: 18}}>
        <div style={{display: "flex"}}>Procurement · Network · Temporal · Physical · Spatial</div>
        <div style={{display: "flex"}}>Signals, not findings</div>
      </div>
    </div>,
    size,
  );
}
