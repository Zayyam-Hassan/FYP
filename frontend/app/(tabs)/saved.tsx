import React, { useState } from 'react';
import { View, FlatList, TouchableOpacity, Text } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useRouter } from 'expo-router';
import SectionHeader from '@/components/SectionHeader';
import AppointmentCard from '@/components/Card/AppointmentCard';
import ReportCard from '@/components/Card/ReportCard';
import EmptyState from '@/components/EmptyState';

export default function SavedScreen() {
  const router = useRouter();
  const [activeTab, setActiveTab] = useState<'appointments' | 'reports'>('appointments');

  // Mock data
  const appointments = [
    {
      id: '1',
      date: 'Dec 15, 2024',
      time: '10:00 AM',
      doctorName: 'Dr. Sarah Johnson',
      specialty: 'Psychiatrist',
      status: 'upcoming' as const,
    },
    {
      id: '2',
      date: 'Dec 10, 2024',
      time: '2:30 PM',
      doctorName: 'Dr. Michael Chen',
      specialty: 'Therapist',
      status: 'completed' as const,
    },
  ];

  const reports = [
    {
      id: '1',
      title: 'Mental Health Assessment',
      date: 'Dec 10, 2024',
      type: 'Assessment Report',
      preview: 'Comprehensive mental health evaluation and recommendations...',
    },
    {
      id: '2',
      title: 'Therapy Session Summary',
      date: 'Dec 5, 2024',
      type: 'Session Report',
      preview: 'Summary of therapy session and progress notes...',
    },
  ];

  return (
    <SafeAreaView className="flex-1 bg-background">
      <View className="flex-1">
        {/* Header */}
        <View className="px-6 pt-4 pb-4">
          <SectionHeader title="My Records" />
          
          {/* Tabs */}
          <View className="flex-row bg-bg-secondary rounded-xl p-1 mb-4 shadow-sm">
            <TouchableOpacity
              onPress={() => setActiveTab('appointments')}
              className={`flex-1 py-3 rounded-lg ${
                activeTab === 'appointments' ? 'bg-primary shadow-md' : ''
              }`}
              activeOpacity={0.7}
            >
              <Text
                className={`text-center font-semibold ${
                  activeTab === 'appointments' ? 'text-white' : 'text-text-secondary'
                }`}
              >
                Appointments
              </Text>
            </TouchableOpacity>
            <TouchableOpacity
              onPress={() => setActiveTab('reports')}
              className={`flex-1 py-3 rounded-lg ${
                activeTab === 'reports' ? 'bg-primary shadow-md' : ''
              }`}
              activeOpacity={0.7}
            >
              <Text
                className={`text-center font-semibold ${
                  activeTab === 'reports' ? 'text-white' : 'text-text-secondary'
                }`}
              >
                Reports
              </Text>
            </TouchableOpacity>
          </View>
        </View>

        {/* Content */}
        {activeTab === 'appointments' ? (
          appointments.length > 0 ? (
            <FlatList
              data={appointments}
              keyExtractor={(item) => item.id}
              renderItem={({ item }) => (
                <View className="px-6">
                  <AppointmentCard
                    date={item.date}
                    time={item.time}
                    doctorName={item.doctorName}
                    specialty={item.specialty}
                    status={item.status}
                    onPress={() => router.push(`/appointments/${item.id}` as any)}
                  />
                </View>
              )}
              contentContainerStyle={{ paddingVertical: 8 }}
              showsVerticalScrollIndicator={false}
            />
          ) : (
            <EmptyState
              title="No Appointments"
              message="You don't have any appointments yet"
              actionLabel="Book Appointment"
              onActionPress={() => router.push('/appointments/book' as any)}
            />
          )
        ) : (
          reports.length > 0 ? (
            <FlatList
              data={reports}
              keyExtractor={(item) => item.id}
              renderItem={({ item }) => (
                <View className="px-6">
                  <ReportCard
                    title={item.title}
                    date={item.date}
                    type={item.type}
                    preview={item.preview}
                    onPress={() => router.push(`/reports/${item.id}` as any)}
                  />
                </View>
              )}
              contentContainerStyle={{ paddingVertical: 8 }}
              showsVerticalScrollIndicator={false}
            />
          ) : (
            <EmptyState
              title="No Reports"
              message="You don't have any reports yet"
            />
          )
        )}
      </View>
    </SafeAreaView>
  );
}
