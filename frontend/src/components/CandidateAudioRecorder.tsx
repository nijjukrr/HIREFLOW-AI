import { AlertCircle, CheckCircle2, Mic, Square } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { ApiError, uploadCandidateAudio } from "../lib/api";

type RecorderState = "idle" | "requesting" | "recording" | "uploading" | "completed" | "error";

function encodeWav(chunks: Float32Array[], sampleRate: number): Blob {
  const length = chunks.reduce((total, chunk) => total + chunk.length, 0);
  const buffer = new ArrayBuffer(44 + length * 2);
  const view = new DataView(buffer);
  const write = (offset: number, value: string) => {
    for (let index = 0; index < value.length; index += 1) view.setUint8(offset + index, value.charCodeAt(index));
  };
  write(0, "RIFF"); view.setUint32(4, 36 + length * 2, true); write(8, "WAVE"); write(12, "fmt ");
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true); view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true); view.setUint16(34, 16, true); write(36, "data");
  view.setUint32(40, length * 2, true);
  let offset = 44;
  for (const chunk of chunks) for (const sample of chunk) {
    const clamped = Math.max(-1, Math.min(1, sample));
    view.setInt16(offset, clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff, true);
    offset += 2;
  }
  return new Blob([buffer], { type: "audio/wav" });
}

export function CandidateAudioRecorder({
  progressId,
  onSubmitted,
  onRecoverableFailure,
}: {
  progressId: string;
  onSubmitted: () => void | Promise<void>;
  onRecoverableFailure: (reason: string, recording?: Blob) => void | Promise<void>;
}) {
  const [state, setState] = useState<RecorderState>("idle");
  const [message, setMessage] = useState("");
  const contextRef = useRef<AudioContext | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const sourceRef = useRef<MediaStreamAudioSourceNode | null>(null);
  const processorRef = useRef<ScriptProcessorNode | null>(null);
  const chunksRef = useRef<Float32Array[]>([]);

  function release() {
    processorRef.current?.disconnect(); sourceRef.current?.disconnect();
    streamRef.current?.getTracks().forEach((track) => track.stop());
    const context = contextRef.current;
    if (context && context.state !== "closed") void context.close();
    processorRef.current = null; sourceRef.current = null; streamRef.current = null; contextRef.current = null;
  }

  useEffect(() => release, []);
  useEffect(() => {
    if (state !== "recording" && state !== "uploading") return;
    const warnBeforeLeaving = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", warnBeforeLeaving);
    return () => window.removeEventListener("beforeunload", warnBeforeLeaving);
  }, [state]);

  async function startRecording() {
    setState("requesting"); setMessage(""); chunksRef.current = [];
    try {
      if (!navigator.mediaDevices?.getUserMedia) throw new Error("Microphone recording is not supported in this browser.");
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true }, video: false });
      const context = new AudioContext();
      const source = context.createMediaStreamSource(stream);
      const processor = context.createScriptProcessor(4096, 1, 1);
      processor.onaudioprocess = (event) => chunksRef.current.push(new Float32Array(event.inputBuffer.getChannelData(0)));
      source.connect(processor); processor.connect(context.destination);
      streamRef.current = stream; contextRef.current = context; sourceRef.current = source; processorRef.current = processor;
      setState("recording");
    } catch (reason) {
      release(); setState("error");
      const failure = reason instanceof Error ? reason.message : "Microphone access could not be started.";
      setMessage(failure); await onRecoverableFailure(failure);
    }
  }

  async function stopRecording() {
    const context = contextRef.current;
    const chunks = chunksRef.current;
    if (!context || chunks.length === 0) { release(); setState("error"); setMessage("No audio was captured. Check your microphone and try again."); return; }
    const sampleRate = context.sampleRate;
    release(); setState("uploading"); setMessage("Uploading securely for transcription…");
    const recording = encodeWav(chunks, sampleRate);
    try {
      const asset = await uploadCandidateAudio(progressId, recording);
      setState("completed"); setMessage(asset.status === "completed" ? "Recording transcribed successfully." : "Recording uploaded and queued for transcription.");
      await onSubmitted();
    } catch (reason) {
      const failure = reason instanceof ApiError ? reason.message : "Recording could not be uploaded.";
      setState("error"); setMessage(failure); await onRecoverableFailure(failure, recording);
    }
  }

  return <section className="candidate-recorder" aria-labelledby="candidate-recorder-title">
    <p className="eyebrow">Consent-gated recording</p><h2 id="candidate-recorder-title">Interview microphone</h2>
    <p>Your browser records audio only after you press Start. Stopping submits a private WAV file for transcription. You can revoke consent at any time.</p>
    <div className="recorder-actions">{state !== "recording" ? <button className="primary-button" disabled={state === "requesting" || state === "uploading"} onClick={() => void startRecording()}><Mic size={16} />{state === "requesting" ? "Requesting microphone…" : "Start recording"}</button> : <button className="danger-button" onClick={() => void stopRecording()}><Square size={15} />Stop and submit</button>}</div>
    {state === "recording" && <p className="recording-status" role="status"><span />Recording in progress. Answer only the approved interview questions.</p>}
    {message && <p className={state === "error" ? "form-error" : "recorder-message"} role={state === "error" ? "alert" : "status"}>{state === "error" ? <AlertCircle size={16} /> : state === "completed" ? <CheckCircle2 size={16} /> : null}{message}</p>}
  </section>;
}
