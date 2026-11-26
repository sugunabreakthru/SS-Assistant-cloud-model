import React, { useState, useEffect, useRef, useMemo } from "react";
import "./App.css";
import Sidebar from "./components/Sidebar";
import Header from "./components/Header";
import SuggestionCards from "./components/SuggestionCards";
import ChatMessage from "./components/ChatMessage";
import ChatInput from "./components/ChatInput";
import SettingsModal from "./components/SettingsModal";
import LoginPage from "./components/LoginPage";
import AnalyticsView from "./components/AnalyticsView";
import DashboardView from "./components/DashboardView";
import { ConversationCharts } from "./components/charts";
import { generateChatTitle } from "./utils/titleGenerator";
import { correctSpelling } from "./utils/spellingCorrector";
import { API_BASE_URL } from "./utils/apiConfig";

export default function App() {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [activeView, setActiveView] = useState("chat");

  // Authentication State
  const [isAuthenticated, setIsAuthenticated] = useState(() => {
    try {
      return localStorage.getItem("sakthi_authenticated") === "true";
    } catch {
      return false;
    }
  });

  const [currentUser, setCurrentUser] = useState(() => {
    try {
      const saved = localStorage.getItem("sakthi_user");
      return saved ? JSON.parse(saved) : { name: "Sakthi Sugars", email: "admin@sakthisugars.com", role: "Enterprise AI System" };
    } catch {
      return { name: "Sakthi Sugars", email: "admin@sakthisugars.com", role: "Enterprise AI System" };
    }
  });

  const handleLogin = (user) => {
    setIsAuthenticated(true);
    if (user) {
      setCurrentUser(user);
      try {
        localStorage.setItem("sakthi_authenticated", "true");
        localStorage.setItem("sakthi_user", JSON.stringify(user));
      } catch {}
    }
    // Always start with a clean New Chat screen on login
    setActiveView("chat");
    handleNewChat();
  };

  const handleLogout = () => {
    setIsAuthenticated(false);
    try {
      localStorage.removeItem("sakthi_authenticated");
    } catch {}
  };
  const [theme, setTheme] = useState(() => {
    try {
      const saved = localStorage.getItem("sakthi_ai_theme");
      if (saved === "dark" || saved === "light") return saved;
      if (typeof window !== "undefined" && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches) {
        return "dark";
      }
    } catch {}
    return "light";
  });

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    try {
      localStorage.setItem("sakthi_ai_theme", theme);
    } catch {}
  }, [theme]);

  const handleToggleTheme = () => {
    setTheme((prev) => (prev === "dark" ? "light" : "dark"));
  };
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [sessions, setSessions] = useState(() => {
    try {
      const saved = localStorage.getItem("sakthi_ai_sessions");
      return saved ? JSON.parse(saved) : [];
    } catch {
      return [];
    }
  });

  const [currentSessionId, setCurrentSessionId] = useState(() => {
    return typeof crypto !== "undefined" && crypto.randomUUID
      ? crypto.randomUUID()
      : "session-" + Date.now();
  });

  const [messages, setMessages] = useState([]);
  const [loadingElapsedMs, setLoadingElapsedMs] = useState(0);

  useEffect(() => {
    let timer;
    if (isLoading) {
      const startTime = Date.now();
      setLoadingElapsedMs(0);
      timer = setInterval(() => {
        setLoadingElapsedMs(Date.now() - startTime);
      }, 100);
    } else {
      setLoadingElapsedMs(0);
    }
    return () => clearInterval(timer);
  }, [isLoading]);

  const currentLoadingStep = useMemo(() => {
    const s = loadingElapsedMs / 1000;
    if (s < 0.4) return { title: "Understanding question & resolving context...", icon: "🧠" };
    if (s < 0.8) return { title: "Retrieving relevant database schema...", icon: "📚" };
    if (s < 1.6) return { title: "Synthesizing qualified T-SQL query...", icon: "⚡" };
    if (s < 2.2) return { title: "Executing query on SQL Server MIS_AI...", icon: "🗄️" };
    return { title: "Grounding verified metrics & synthesizing answer...", icon: "✍️" };
  }, [loadingElapsedMs]);
  const [chartsVisible, setChartsVisible] = useState(false);
  const [isGeneratingCharts, setIsGeneratingCharts] = useState(false);
  const [sessionCharts, setSessionCharts] = useState({});

  const chatContainerRef = useRef(null);
  const abortControllerRef = useRef(null);
  const sessionsRef = useRef(sessions);

  useEffect(() => {
    sessionsRef.current = sessions;
  }, [sessions]);

  // Sync sessions to localStorage without massive raw tabular data to prevent 5MB quota exhaustion
  useEffect(() => {
    try {
      const safeSessions = sessions.map((s) => ({
        ...s,
        messages: (s.messages || []).map((m) => {
          const { data, ...cleanMsg } = m;
          return {
            ...cleanMsg,
            data: Array.isArray(data) ? data.slice(0, 5) : [],
          };
        }),
      }));
      localStorage.setItem("sakthi_ai_sessions", JSON.stringify(safeSessions));
      if (currentSessionId) {
        localStorage.setItem("sakthi_ai_current_session", currentSessionId);
      }
    } catch (e) {
      console.warn("LocalStorage save skipped:", e);
    }
  }, [sessions, currentSessionId]);

  // 1. Fetch conversation list from PostgreSQL on mount to populate the UI Sidebar
  useEffect(() => {
    let isMounted = true;
    const fetchConversations = async () => {
      try {
        const res = await fetch(`${API_BASE_URL}/api/conversations?limit=100`);
        if (res.ok) {
          const data = await res.json();
          if (isMounted && Array.isArray(data.conversations) && data.conversations.length > 0) {
            setSessions((prev) => {
              const serverConvs = data.conversations;
              const mergedMap = new Map();

              // Add server conversations from DB first, converting raw question strings into ChatGPT-style topic titles
              for (const sc of serverConvs) {
                const existing = prev.find((p) => p.id === sc.id);
                const rawTitle = sc.title || existing?.title || "Sakthi Sugars Chat";
                const smartTitle = generateChatTitle(rawTitle);
                mergedMap.set(sc.id, {
                  id: sc.id,
                  title: smartTitle,
                  messages: existing?.messages || [],
                  createdAt: sc.created_at,
                  updatedAt: sc.updated_at,
                });
              }

              // Preserve any unsynced local sessions
              for (const p of prev) {
                if (!mergedMap.has(p.id)) {
                  mergedMap.set(p.id, p);
                }
              }

              return Array.from(mergedMap.values());
            });

            // Preserve clean New Chat landing state; past chats only open when user explicitly clicks recent chats list
          }
        }
      } catch (err) {
        console.warn("Could not fetch conversations from database:", err);
      }
    };

    fetchConversations();
    return () => {
      isMounted = false;
    };
  }, []);

  // 2. Load active session messages from memory or fetch directly from PostgreSQL DB
  useEffect(() => {
    if (!currentSessionId) {
      setMessages([]);
      setChartsVisible(false);
      return;
    }

    const current = sessionsRef.current.find((s) => s.id === currentSessionId);
    if (current && Array.isArray(current.messages) && current.messages.length > 0) {
      setMessages(current.messages);
      const cached = sessionCharts[currentSessionId];
      const hasLocalData = current.messages.some(
        (m) => m.role === "assistant" && Array.isArray(m.data) && m.data.length > 0
      );
      if (!cached && !hasLocalData) {
        setChartsVisible(false);
      }
      return;
    }

    // Fetch messages from backend PostgreSQL
    let isMounted = true;
    const loadHistory = async () => {
      try {
        const res = await fetch(`${API_BASE_URL}/api/history/${currentSessionId}`);
        if (res.ok) {
          const hist = await res.json();
          if (isMounted && Array.isArray(hist.messages) && hist.messages.length > 0) {
            setMessages(hist.messages);
            setSessions((prev) =>
              prev.map((s) =>
                s.id === currentSessionId ? { ...s, messages: hist.messages } : s
              )
            );
            return;
          }
        }
      } catch (e) {
        console.warn("Could not load history for session:", e);
      }
      if (isMounted) {
        setMessages([]);
        setChartsVisible(false);
      }
    };
    loadHistory();
    return () => {
      isMounted = false;
    };
  }, [currentSessionId]);

  // Determine available charts for the current session
  const currentCharts = useMemo(() => {
    return sessionCharts[currentSessionId] || [];
  }, [sessionCharts, currentSessionId]);

  // Check if conversation has chartable data
  const hasChartableData = useMemo(() => {
    if (currentCharts.length > 0) return true;
    return messages.some(
      (m) => m.role === "assistant" && Array.isArray(m.data) && m.data.length > 0
    );
  }, [currentCharts, messages]);

  const chartCount = useMemo(() => {
    if (currentCharts.length > 0) return currentCharts.length;
    return messages.filter(
      (m) => m.role === "assistant" && Array.isArray(m.data) && m.data.length > 0
    ).length;
  }, [currentCharts, messages]);

  // Keyboard shortcut: Ctrl + K for New Chat
  useEffect(() => {
    const handleKeyDown = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === "k") {
        e.preventDefault();
        handleNewChat();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  // Scroll behavior:
  // 1. While loading, keep the question & typing status in view.
  // 2. When assistant response arrives, smoothly align to the Executive Summary (top of assistant message),
  //    allowing the user to read the summary first without jumping past tables to the bottom.
  const prevMessagesLength = useRef(messages.length);
  const prevIsLoading = useRef(isLoading);

  useEffect(() => {
    if (messages.length === 0) {
      prevMessagesLength.current = 0;
      prevIsLoading.current = isLoading;
      return;
    }

    const lastMsg = messages[messages.length - 1];

    if (lastMsg?.role === "assistant" && !isLoading && prevIsLoading.current) {
      // Response just generated: scroll directly to the Executive Summary at top of assistant message
      setTimeout(() => {
        const el = document.getElementById("latest-assistant-message");
        if (el && chatContainerRef.current) {
          const containerRect = chatContainerRef.current.getBoundingClientRect();
          const elRect = el.getBoundingClientRect();
          const targetTop = elRect.top - containerRect.top + chatContainerRef.current.scrollTop - 14;
          chatContainerRef.current.scrollTo({
            top: Math.max(0, targetTop),
            behavior: "smooth",
          });
        }
      }, 60);
    } else if (isLoading) {
      // While question is being processed, scroll down to the loader
      if (chatContainerRef.current) {
        chatContainerRef.current.scrollTo({
          top: chatContainerRef.current.scrollHeight,
          behavior: "smooth",
        });
      }
    }

    prevMessagesLength.current = messages.length;
    prevIsLoading.current = isLoading;
  }, [messages, isLoading]);

  const handleNewChat = () => {
    const newId = typeof crypto !== "undefined" && crypto.randomUUID
      ? crypto.randomUUID()
      : "session-" + Date.now();
    setCurrentSessionId(newId);
    setMessages([]);
    setChartsVisible(false);
    try {
      localStorage.removeItem("sakthi_ai_current_session");
    } catch {}
  };

  const handleDeleteSession = async (sessionId) => {
    const updated = sessions.filter((s) => s.id !== sessionId);
    setSessions(updated);
    setSessionCharts((prev) => {
      const copy = { ...prev };
      delete copy[sessionId];
      return copy;
    });
    if (currentSessionId === sessionId) {
      if (updated.length > 0) {
        setCurrentSessionId(updated[0].id);
      } else {
        handleNewChat();
      }
    }

    try {
      await fetch(`${API_BASE_URL}/api/conversations/${sessionId}`, {
        method: "DELETE",
      });
    } catch (e) {
      console.warn("Failed to delete conversation on server:", e);
    }
  };

  const handleRenameSession = async (sessionId, newTitle) => {
    setSessions((prev) =>
      prev.map((s) => (s.id === sessionId ? { ...s, title: newTitle } : s))
    );

    try {
      await fetch(`${API_BASE_URL}/api/conversations/${sessionId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: newTitle }),
      });
    } catch (e) {
      console.warn("Failed to rename conversation on server:", e);
    }
  };

  const analyticsFetchedRef = useRef(new Set());

  const loadChartsForSession = async (sessionId, sessionMessages = []) => {
    if (!sessionId) return [];
    if (sessionCharts[sessionId]?.length > 0) {
      return sessionCharts[sessionId];
    }

    setIsGeneratingCharts(true);
    try {
      const chartableItems = [];
      let lastUserQuestion = "";
      for (const m of sessionMessages) {
        if (m.role === "user") {
          lastUserQuestion = m.content;
        } else if (m.role === "assistant" && Array.isArray(m.data) && m.data.length > 0) {
          chartableItems.push({
            message: m,
            question: m.question || lastUserQuestion || "Sakthi Sugars Business Intelligence",
          });
        }
      }

      const generatedCharts = [];
      for (const item of chartableItems) {
        const m = item.message;
        if (m.visualization) {
          generatedCharts.push({
            message_id: m.id,
            question: item.question,
            sql: m.sql,
            visualization: m.visualization,
            data: m.data,
            columns: m.columns,
            row_count: m.data.length,
          });
        } else {
          const res = await fetch(`${API_BASE_URL}/api/charts/generate`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              question: item.question,
              sql: m.sql,
              rows: m.data,
              columns: m.columns,
              intent: m.intent,
            }),
          });
          if (res.ok) {
            const result = await res.json();
            if (result.success && result.visualization) {
              generatedCharts.push({
                message_id: m.id,
                question: item.question,
                sql: m.sql,
                visualization: result.visualization,
                data: m.data,
                columns: m.columns,
                row_count: m.data.length,
              });
            }
          }
        }
      }

      // Fallback: Check backend history when local messages lack data arrays
      if (generatedCharts.length === 0) {
        const histRes = await fetch(`${API_BASE_URL}/api/conversations/${sessionId}/charts`);
        if (histRes.ok) {
          const histData = await histRes.json();
          if (histData.charts && histData.charts.length > 0) {
            generatedCharts.push(...histData.charts);
          }
        }
      }

      if (generatedCharts.length > 0) {
        setSessionCharts((prev) => ({
          ...prev,
          [sessionId]: generatedCharts,
        }));
      }
      return generatedCharts;
    } catch (err) {
      console.error("Failed to generate charts:", err);
      return [];
    } finally {
      setIsGeneratingCharts(false);
    }
  };

  // Auto-load charts when entering Analytics view for an existing session
  useEffect(() => {
    if (activeView !== "analytics" || !currentSessionId) return;
    if (sessionCharts[currentSessionId]?.length > 0) return;
    const isKnownSession =
      messages.length > 0 || sessions.some((s) => s.id === currentSessionId);
    if (!isKnownSession || analyticsFetchedRef.current.has(currentSessionId)) return;

    analyticsFetchedRef.current.add(currentSessionId);
    loadChartsForSession(currentSessionId, messages);
  }, [activeView, currentSessionId, messages, sessions, sessionCharts]);

  // Toggle on-demand charts with caching and automatic generation
  const handleToggleCharts = async () => {
    if (chartsVisible) {
      setChartsVisible(false);
      return;
    }

    const charts = await loadChartsForSession(currentSessionId, messages);
    if (charts.length > 0) {
      setChartsVisible(true);
    } else {
      alert("No structured numerical query results found in this conversation to visualize.");
    }
  };

  const handleSendMessage = async (textToSend) => {
    const rawText = (textToSend || input).trim();
    if (!rawText || isLoading) return;

    // Auto-correct spelling mistakes
    const { correctedText, hasCorrections, corrections } = correctSpelling(rawText);
    const questionText = correctedText || rawText;

    const userMessage = {
      id: "msg-" + Date.now(),
      role: "user",
      content: questionText,
      originalContent: hasCorrections ? rawText : null,
      corrections: hasCorrections ? corrections : null,
      timestamp: new Date().toISOString(),
    };

    const newMessages = [...messages, userMessage];
    setMessages(newMessages);
    setInput("");
    setIsLoading(true);

    // Save ChatGPT-style smart topic title for the conversation
    const sessionTitle = generateChatTitle(questionText);

    abortControllerRef.current = new AbortController();

    try {
      const response = await fetch(`${API_BASE_URL}/api/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          message: questionText.trim(),
          conversation_id: currentSessionId,
        }),
        signal: abortControllerRef.current.signal,
      });

      if (!response.ok) {
        throw new Error(`Server returned status ${response.status}`);
      }

      const data = await response.json();

      const assistantMessage = {
        id: "msg-" + (Date.now() + 1),
        role: "assistant",
        question: questionText.trim(),
        content: data.answer || "No response received from the database.",
        clarification: data.clarification || null,
        suggestions: data.suggestions || [],
        sql: data.sql,
        status: data.status,
        error: data.error,
        data: data.data || [],
        columns: data.columns || [],
        visualization: data.visualization || null,
        intent: data.intent,
        rowCount: data.row_count,
        responseTimeMs: data.response_time_ms,
        timings: data.timings || data.diagnostics?.timings_ms || null,
        diagnostics: data.diagnostics || null,
        timestamp: new Date().toISOString(),
      };

      const finalMessages = [...newMessages, assistantMessage];
      setMessages(finalMessages);

      // Invalidate cached charts for this session so fresh queries are included on next toggle
      setSessionCharts((prev) => {
        const copy = { ...prev };
        delete copy[currentSessionId];
        return copy;
      });

      // Update sessions list with smart conversation title
      const finalTitle = data.conversation_title ? generateChatTitle(data.conversation_title) : sessionTitle;
      setSessions((prev) => {
        const index = prev.findIndex((s) => s.id === currentSessionId);
        if (index >= 0) {
          const updated = [...prev];
          const currentTitle = updated[index].title;
          const needsTitleUpdate = !currentTitle || currentTitle === "New Chat" || currentTitle === "Sakthi Sugars Chat" || currentTitle.includes("...");
          updated[index] = {
            ...updated[index],
            title: needsTitleUpdate ? finalTitle : currentTitle,
            messages: finalMessages,
            updatedAt: Date.now(),
          };
          return updated;
        } else {
          return [
            {
              id: currentSessionId,
              title: finalTitle,
              messages: finalMessages,
              createdAt: Date.now(),
              updatedAt: Date.now(),
            },
            ...prev,
          ];
        }
      });
    } catch (err) {
      if (err.name === "AbortError") {
        console.log("Request aborted by user.");
      } else {
        console.error("Chat error:", err);
        const errorMessage = {
          id: "msg-" + (Date.now() + 1),
          role: "assistant",
          content: `⚠️ Failed to get answer: ${err.message}. Please ensure the backend server is running on ${API_BASE_URL}.`,
          timestamp: new Date().toISOString(),
        };
        setMessages([...newMessages, errorMessage]);
      }
    } finally {
      setIsLoading(false);
    }
  };

  const handleStop = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    setIsLoading(false);
  };

  // Show Login Page if not authenticated
  if (!isAuthenticated) {
    return (
      <LoginPage
        onLogin={handleLogin}
        theme={theme}
        onToggleTheme={handleToggleTheme}
      />
    );
  }

  return (
    <div className="app-container">
      {/* Collapsible Sidebar / Icon Rail */}
      <Sidebar
        isOpen={sidebarOpen}
        onToggleSidebar={() => setSidebarOpen(!sidebarOpen)}
        sessions={sessions}
        currentSessionId={currentSessionId}
        onSelectSession={(id) => {
          analyticsFetchedRef.current.delete(id);
          setCurrentSessionId(id);
        }}
        onNewChat={handleNewChat}
        onDeleteSession={handleDeleteSession}
        onRenameSession={handleRenameSession}
        activeView={activeView}
        onSelectView={setActiveView}
        user={currentUser}
      />

      {/* Main Canvas */}
      <main className="main-canvas">
        <Header
          sidebarOpen={sidebarOpen}
          onToggleSidebar={() => setSidebarOpen(!sidebarOpen)}
          theme={theme}
          onToggleTheme={handleToggleTheme}
          centerTitle={
            activeView === "dashboard"
              ? "Dashboard"
              : activeView === "analytics"
                ? "Performance Analytics"
                : ""
          }
          leftSubtitle=""
          hasChartableData={activeView === "chat" && hasChartableData}
          chartsVisible={chartsVisible}
          onToggleCharts={handleToggleCharts}
          isGeneratingCharts={isGeneratingCharts}
          chartCount={chartCount}
          user={currentUser}
          onLogout={handleLogout}
          onOpenSettings={() => setSettingsOpen(true)}
        />

        {activeView === "dashboard" ? (
          <DashboardView apiBaseUrl={API_BASE_URL} />
        ) : activeView === "analytics" ? (
          <AnalyticsView
            apiBaseUrl={API_BASE_URL}
            sessions={sessions}
            currentSessionId={currentSessionId}
            messages={messages}
            charts={currentCharts}
            isGeneratingCharts={isGeneratingCharts}
            onSelectSession={(id) => {
              analyticsFetchedRef.current.delete(id);
              setCurrentSessionId(id);
            }}
            onBackToDashboard={() => setActiveView("chat")}
            onRunPrompt={(prompt) => {
              setActiveView("chat");
              handleSendMessage(prompt);
            }}
          />
        ) : (
          <>
            {/* Dedicated Conversation Visualizations Section (shown on-demand) */}
            {chartsVisible && (
              <ConversationCharts
                charts={currentCharts}
                onClose={() => setChartsVisible(false)}
                conversationTitle={sessions.find((s) => s.id === currentSessionId)?.title || "Current Conversation"}
              />
            )}

            {/* Chat Thread */}
            <div className="chat-messages-container" ref={chatContainerRef}>
              <div className="chat-content-wrap">
                {messages.length === 0 ? (
                  <SuggestionCards />
                ) : (
                  messages.map((msg, idx) => (
                    <ChatMessage
                      key={msg.id}
                      message={msg}
                      onSelectFilter={(selection) =>
                        handleSendMessage(selection.text || selection.label || selection)
                      }
                      onSendMessage={(text) => handleSendMessage(text)}
                      onRegenerate={(question) => handleSendMessage(question)}
                      isLastMessage={idx === messages.length - 1}
                    />
                  ))
                )}

                {/* Loading Indicator with Live Latency Tracker */}
                {isLoading && (
                  <div className="message-row assistant animate-fade-in">
                    <div className="message-avatar assistant">
                      <div className="typing-logo-pulse" />
                    </div>
                    <div className="message-bubble-wrapper">
                      <div className="message-bubble loading-bubble">
                        <div className="loading-header-row">
                          <div className="typing-indicator">
                            <div className="typing-dot"></div>
                            <div className="typing-dot"></div>
                            <div className="typing-dot"></div>
                          </div>
                          <div className="live-latency-pill">
                            <span className="live-timer-dot" />
                            <span className="live-timer-text">{(loadingElapsedMs / 1000).toFixed(1)}s</span>
                          </div>
                        </div>
                        <div className="loading-step-row">
                          <span className="loading-step-icon">{currentLoadingStep.icon}</span>
                          <span className="loading-step-text">{currentLoadingStep.title}</span>
                        </div>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* Floating Capsule Input */}
            <ChatInput
              input={input}
              setInput={setInput}
              onSend={(text) => handleSendMessage(text || input)}
              isLoading={isLoading}
              onStop={handleStop}
            />
          </>
        )}
      </main>

      {/* Settings Modal */}
      <SettingsModal
        isOpen={settingsOpen}
        onClose={() => setSettingsOpen(false)}
      />
    </div>
  );
}

