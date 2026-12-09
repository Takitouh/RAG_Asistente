import { documentTitle } from '../utils/documentPresentation';
import React, { useState, useCallback } from 'react';
import { useActiveVersion } from '../hooks/useActiveVersion';
import { useChat } from '../hooks/useChat';
import { ChatContainer } from '../components/chat/ChatContainer';
import { ChatInput } from '../components/chat/ChatInput';

export const ChatPage: React.FC = () => {
  const {
    activeVersion,
    corpusFingerprint,
    hasActiveVersion,
    versionChangedWarning,
    dismissWarning,
    isLoading: isCheckingCorpus,
    error: corpusError,
  } = useActiveVersion();

  const { messages, isLoading, sendMessage, clearChat } = useChat(corpusFingerprint);
  const [selectedPrompt, setSelectedPrompt] = useState<string>('');
  const [conversation, setConversation] = useState(0);

  const handleSelectPrompt = (prompt: string) => {
    setSelectedPrompt(prompt);

  };

  const clearPrompt = useCallback(() => setSelectedPrompt(''), []);

  const startConversation = () => {
    clearChat();
    clearPrompt();
    setConversation((previous) => previous + 1);
  };

  return (
    <div className="flex-1 flex flex-col min-h-0 bg-slate-50">
      {messages.length > 0 && (
        <div className="flex justify-end px-4 sm:px-6 lg:px-8 pt-3">
          <button type="button" onClick={startConversation}
            className="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100">
            Nueva conversación
          </button>
        </div>
      )}
      <ChatContainer
        messages={messages}
        isLoading={isLoading}
        activeVersion={activeVersion}
        onSelectPrompt={handleSelectPrompt}
        versionChangedWarning={versionChangedWarning}
        onDismissVersionWarning={dismissWarning}
      />
      <ChatInput
        key={conversation}
        onSendMessage={sendMessage}
        isLoading={isLoading}
        hasActiveVersion={hasActiveVersion}
        isCheckingCorpus={isCheckingCorpus}
        corpusError={Boolean(corpusError)}
        activeVersionName={activeVersion ? documentTitle(activeVersion.nombre, activeVersion.tipo, activeVersion.codigo) : undefined}
        initialValue={selectedPrompt}
        onClearInitialValue={clearPrompt}
      />
    </div>
  );
};
