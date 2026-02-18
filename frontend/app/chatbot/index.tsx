import React, { useState, useRef, useEffect } from 'react';
import { View, FlatList, TextInput, TouchableOpacity, Text, KeyboardAvoidingView, Platform } from 'react-native';
import { SafeAreaView, useSafeAreaInsets } from 'react-native-safe-area-context';
import Header from '@/components/Header';
import Card from '@/components/Card';

interface Message {
  id: string;
  text: string;
  sender: 'user' | 'bot';
  timestamp: Date;
}

export default function ChatbotScreen() {
  const insets = useSafeAreaInsets();
  const [messages, setMessages] = useState<Message[]>([
    {
      id: '1',
      text: 'Hello! I\'m your HealthSage assistant. I\'m here to help you with your health-related questions. How can I assist you today?',
      sender: 'bot',
      timestamp: new Date(),
    },
  ]);
  const [inputText, setInputText] = useState('');
  const flatListRef = useRef<FlatList>(null);

  useEffect(() => {
    // Auto-scroll to bottom when new message is added
    if (messages.length > 0) {
      setTimeout(() => {
        flatListRef.current?.scrollToEnd({ animated: true });
      }, 100);
    }
  }, [messages]);

  const handleSend = () => {
    if (!inputText.trim()) return;

    const userMessage: Message = {
      id: Date.now().toString(),
      text: inputText.trim(),
      sender: 'user',
      timestamp: new Date(),
    };

    setMessages((prev) => [...prev, userMessage]);
    setInputText('');

    // Simulate bot response
    setTimeout(() => {
      const botMessage: Message = {
        id: (Date.now() + 1).toString(),
        text: 'Thank you for your message. I understand you\'re looking for health information. Let me help you with that. Could you provide more details about what specific health concern you\'d like to discuss?',
        sender: 'bot',
        timestamp: new Date(),
      };
      setMessages((prev) => [...prev, botMessage]);
    }, 1000);
  };

  const renderMessage = ({ item }: { item: Message }) => {
    const isUser = item.sender === 'user';
    return (
      <View
        className={`mb-4 px-4 ${isUser ? 'items-end' : 'items-start'}`}
      >
        <View className="flex-row items-start max-w-[80%]">
          {!isUser && (
            <View className="w-10 h-10 bg-primary rounded-full items-center justify-center mr-3 mt-1 shadow-md">
              <Text className="text-white text-xs font-bold">HS</Text>
            </View>
          )}
          <Card
            className={`${
              isUser 
                ? 'bg-primary rounded-2xl rounded-tr-sm shadow-md' 
                : 'bg-bg-secondary rounded-2xl rounded-tl-sm border border-border/50'
            }`}
            padding="sm"
          >
            <Text
              className={`text-sm leading-5 ${
                isUser ? 'text-white' : 'text-text'
              }`}
            >
              {item.text}
            </Text>
          </Card>
          {isUser && (
            <View className="w-10 h-10 bg-primary/20 rounded-full items-center justify-center ml-3 mt-1 border-2 border-primary/30">
              <Text className="text-primary text-xs font-bold">You</Text>
            </View>
          )}
        </View>
        <Text className="text-xs text-text-tertiary mt-1 px-2">
          {item.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
        </Text>
      </View>
    );
  };

  return (
    <SafeAreaView className="flex-1 bg-background" edges={['top']}>
      <Header title="HealthSage Assistant" showBack />
      <KeyboardAvoidingView
        behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
        className="flex-1"
        keyboardVerticalOffset={Platform.OS === 'ios' ? 90 : 0}
      >
        <FlatList
          ref={flatListRef}
          data={messages}
          keyExtractor={(item) => item.id}
          renderItem={renderMessage}
          contentContainerStyle={{ 
            paddingVertical: 16, 
            paddingBottom: 120,
            paddingTop: 8,
          }}
          showsVerticalScrollIndicator={false}
          onContentSizeChange={() => flatListRef.current?.scrollToEnd({ animated: true })}
        />
        
        {/* Input Bar */}
        <View 
          className="absolute left-0 right-0 bg-background border-t border-border px-4 pt-3"
          style={{ 
            bottom: 0,
            paddingBottom: Math.max(insets.bottom, 12),
          }}
        >
          <View className="flex-row items-end">
            <View className="flex-1 bg-bg-secondary rounded-full px-4 py-3 mr-3 border border-border shadow-sm">
              <TextInput
                className="text-base text-text"
                placeholder="Type your message..."
                placeholderTextColor="#9CA3AF"
                value={inputText}
                onChangeText={setInputText}
                multiline
                maxLength={500}
                style={{ maxHeight: 100 }}
              />
            </View>
            <TouchableOpacity
              onPress={handleSend}
              disabled={!inputText.trim()}
              className={`w-12 h-12 rounded-full items-center justify-center shadow-md ${
                inputText.trim() ? 'bg-primary' : 'bg-text-disabled'
              }`}
              activeOpacity={0.7}
            >
              <Text className="text-white text-lg font-bold">→</Text>
            </TouchableOpacity>
          </View>
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}
