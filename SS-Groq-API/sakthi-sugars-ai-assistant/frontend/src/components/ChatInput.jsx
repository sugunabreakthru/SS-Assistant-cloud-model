import React, { useRef, useEffect, useState } from "react";
import { Plus, Mic, ArrowUp, Square, Loader2, Sparkles, AlertCircle } from "lucide-react";
import { correctSpelling } from "../utils/spellingCorrector";
import { API_BASE_URL } from "../utils/apiConfig";

export default function ChatInput({
  input,
  setInput,
  onSend,
  isLoading,
  onStop,
}) {
  const textareaRef = useRef(null);
  const [isRecording, setIsRecording] = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [recordingDuration, setRecordingDuration] = useState(0);
  const [micError, setMicError] = useState(null);

  const mediaRecorderRef = useRef(null);
  const audioChunksRef = useRef([]);
  const timerRef = useRef(null);

  // Auto-resize textarea based on content
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
      textareaRef.current.style.height = `${Math.min(
        textareaRef.current.scrollHeight,
        160
      )}px`;
    }
  }, [input]);

  // Clean up recording timer on unmount
  useEffect(() => {
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, []);

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      if (!isLoading && input.trim()) {
        const { correctedText } = correctSpelling(input.trim());
        if (onSend) {
          onSend(correctedText || input.trim());
        }
      }
    }
  };

  const startRecording = async () => {
    setMicError(null);

    // Check mediaDevices support
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      // Fallback to Web Speech Recognition if MediaRecorder is unavailable
      fallbackWebSpeech();
      return;
    }

    try {
      audioChunksRef.current = [];
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });

      // Pick best supported mimeType
      let mimeType = "";
      if (MediaRecorder.isTypeSupported("audio/webm;codecs=opus")) {
        mimeType = "audio/webm;codecs=opus";
      } else if (MediaRecorder.isTypeSupported("audio/webm")) {
        mimeType = "audio/webm";
      } else if (MediaRecorder.isTypeSupported("audio/mp4")) {
        mimeType = "audio/mp4";
      }

      const mediaRecorder = new MediaRecorder(
        stream,
        mimeType ? { mimeType } : undefined
      );
      mediaRecorderRef.current = mediaRecorder;

      mediaRecorder.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) {
          audioChunksRef.current.push(e.data);
        }
      };

      mediaRecorder.onstop = async () => {
        // Stop all tracks to release mic hardware
        stream.getTracks().forEach((track) => track.stop());

        const finalMime = mediaRecorder.mimeType || "audio/webm";
        const audioBlob = new Blob(audioChunksRef.current, { type: finalMime });

        if (audioBlob.size > 500) {
          await transcribeWithWhisper(audioBlob);
        } else {
          setMicError("Audio too short. Please try speaking again.");
          setTimeout(() => setMicError(null), 3000);
        }
      };

      mediaRecorder.start(250);
      setIsRecording(true);
      setRecordingDuration(0);

      timerRef.current = setInterval(() => {
        setRecordingDuration((prev) => prev + 1);
      }, 1000);
    } catch (err) {
      console.error("Microphone access error:", err);
      setMicError("Microphone access denied. Please allow microphone in browser.");
      setTimeout(() => setMicError(null), 4000);
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && isRecording) {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
      if (timerRef.current) {
        clearInterval(timerRef.current);
        timerRef.current = null;
      }
    }
  };

  const toggleRecording = () => {
    if (isRecording) {
      stopRecording();
    } else {
      startRecording();
    }
  };

  const fallbackWebSpeech = () => {
    const SpeechRecognition =
      window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SpeechRecognition) {
      alert("Microphone recording is not supported in this browser.");
      return;
    }

    try {
      const recognition = new SpeechRecognition();
      recognition.lang = "en-IN";
      recognition.continuous = false;
      recognition.interimResults = false;

      recognition.onstart = () => setIsRecording(true);
      recognition.onend = () => setIsRecording(false);
      recognition.onerror = () => setIsRecording(false);

      recognition.onresult = (e) => {
        const transcript = e.results[0][0].transcript;
        setInput((prev) => (prev ? `${prev} ${transcript}` : transcript));
      };

      recognition.start();
    } catch (e) {
      console.error(e);
      setIsRecording(false);
    }
  };

  const transcribeWithWhisper = async (audioBlob) => {
    setIsTranscribing(true);
    setMicError(null);
    try {
      const formData = new FormData();
      formData.append("file", audioBlob, "speech.webm");

      const response = await fetch(`${API_BASE_URL}/api/transcribe`, {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        const errJson = await response.json().catch(() => ({}));
        throw new Error(errJson.detail || `Server status ${response.status}`);
      }

      const data = await response.json();
      if (data.text) {
        const text = data.text.trim();
        // Ignore silence artifacts, dots, or empty responses
        if (text && text !== "." && text !== ".." && text !== "..." && text.length > 2) {
          setInput((prev) =>
            prev.trim() ? `${prev.trim()} ${text}` : text
          );
        }
      }
    } catch (err) {
      console.error("Whisper transcription error:", err);
      setMicError("Transcription error. Please check server.");
      setTimeout(() => setMicError(null), 3000);
    } finally {
      setIsTranscribing(false);
      setRecordingDuration(0);
      setTimeout(() => textareaRef.current?.focus(), 100);
    }
  };

  const formatDuration = (seconds) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}:${secs < 10 ? "0" : ""}${secs}`;
  };

  return (
    <div className="chat-input-container-v2">
      {micError && (
        <div className="mic-error-banner animate-fade-in">
          <AlertCircle size={14} />
          <span>{micError}</span>
        </div>
      )}

      <div className={`chat-input-capsule ${isRecording ? "recording-active" : ""}`}>
        {/* 1. Left Attachment Plus Button */}
        <button
          type="button"
          className="capsule-btn left-plus"
          title="Add prompt attachment"
          onClick={() => {}}
        >
          <Plus size={20} strokeWidth={2.2} />
        </button>

        {/* 2. Textarea or Recording Status */}
        {isRecording ? (
          <div className="recording-status-box">
            <div className="recording-pulse-dot" />
            <span className="recording-text">
              Listening with Whisper Large V3... ({formatDuration(recordingDuration)})
            </span>
            <button
              type="button"
              className="stop-rec-btn"
              onClick={stopRecording}
              title="Click when done speaking"
            >
              Done Speaking
            </button>
          </div>
        ) : isTranscribing ? (
          <div className="transcribing-status-box">
            <Loader2 size={18} className="spinner-icon" />
            <span className="transcribing-text">
              Transcribing & normalizing audio...
            </span>
          </div>
        ) : (
          <textarea
            ref={textareaRef}
            className="capsule-textarea"
            rows={1}
            placeholder="Ask anything about Sakthi Sugars (e.g. sugar production, cane crushing trend, recovery rates)..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={isLoading}
          />
        )}

        {/* 3. Right Action Tools Divider & Buttons */}
        <div className="capsule-actions-right">
          <div className="capsule-divider" />



          {/* Voice Microphone Input (Whisper-large-v3) */}
          <button
            type="button"
            className={`capsule-btn mic-btn ${isRecording ? "recording" : ""} ${
              isTranscribing ? "transcribing" : ""
            }`}
            onClick={toggleRecording}
            title={
              isRecording
                ? "Click to finish recording"
                : "Speak question (Whisper Large V3)"
            }
          >
            {isTranscribing ? (
              <Loader2 size={19} className="spinner-icon" />
            ) : (
              <Mic size={20} />
            )}
          </button>

          {/* Send / Stop Button */}
          {isLoading ? (
            <button
              type="button"
              className="capsule-send-btn stop"
              onClick={onStop}
              title="Stop generating"
            >
              <Square size={15} fill="currentColor" />
            </button>
          ) : (
            <button
              type="button"
              className="capsule-send-btn"
              onClick={() => {
                if (!isLoading && input.trim()) {
                  const { correctedText } = correctSpelling(input.trim());
                  if (onSend) {
                    onSend(correctedText || input.trim());
                  }
                }
              }}
              disabled={!input.trim() || isRecording || isTranscribing}
              title="Send message (Enter)"
            >
              <ArrowUp size={20} strokeWidth={2.4} />
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
