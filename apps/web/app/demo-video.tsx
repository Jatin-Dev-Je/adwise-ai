"use client";

import { useRef, useState, type ReactNode } from "react";
import { Play, X } from "lucide-react";
import "./demo-video.css";

const movie = "/demo/adwise-720p.mp4";

export function DemoVideo({ children }: { children?: ReactNode }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const player = useRef<HTMLVideoElement>(null);
  const [failed, setFailed] = useState(false);

  function open() {
    const video = player.current!;
    setFailed(false);
    dialog.current!.showModal();
    // Load only on a user gesture, including on browsers with strict autoplay policies.
    video.src = movie;
    void video.play().catch(() => {
      // Native controls remain available if playback requires another gesture.
      if (video.error) setFailed(true);
    });
  }

  function stop() {
    const video = player.current!;
    video.pause();
    video.removeAttribute("src");
    video.load();
  }

  return (
    <>
      <button
        type="button"
        className={children ? "product-preview" : "button small tour-shortcut"}
        aria-label="Watch product demo, 50 seconds"
        aria-haspopup="dialog"
        onClick={open}
      >
        {children ?? <><Play size={14} fill="currentColor" /><span>Watch demo</span></>}
      </button>
      <dialog
        ref={dialog}
        className="tour-dialog"
        aria-label="Adwise AI product demo"
        onClose={stop}
        onClick={event => {
          if (event.target === event.currentTarget) dialog.current?.close();
        }}
      >
        <div className="tour-header">
          <strong>Adwise AI demo</strong>
          <span>0:50</span>
          <button type="button" aria-label="Close demo" onClick={() => dialog.current?.close()}>
            <X size={20} />
          </button>
        </div>
        <video
          ref={player}
          aria-label="Investigate a drop in return on ad spend and compare two budget plans"
          controls
          playsInline
          preload="none"
          onError={() => setFailed(true)}
          hidden={failed}
        />
        {failed && <p role="alert">Video playback failed. Download the MP4 or read the walkthrough below.</p>}
        <div className="tour-footer">
          <a href="/demo/walkthrough.txt" target="_blank" rel="noopener">Read walkthrough</a>
          <a href={movie} download="Adwise-AI-Demo-720p.mp4">Download MP4</a>
        </div>
      </dialog>
    </>
  );
}
