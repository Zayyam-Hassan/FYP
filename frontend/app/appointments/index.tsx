import React, { useState, useEffect } from 'react';
import { View, FlatList, RefreshControl, Text } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useRouter } from 'expo-router';
import Header from '@/components/Header';
import AppointmentCard from '@/components/Card/AppointmentCard';
import EmptyState from '@/components/EmptyState';
import Button from '@/components/Button';
import Loader from '@/components/Loader';
import { appointmentsService, Appointment } from '@/services/appointments';

export default function AppointmentsScreen() {
  const router = useRouter();
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadAppointments = async () => {
    try {
      setError(null);
      const response = await appointmentsService.getAppointments({
        page: 1,
        limit: 100,
      });
      setAppointments(response.items);
    } catch (err: any) {
      console.error('Error loading appointments:', err);
      setError(err.message || 'Failed to load appointments');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    loadAppointments();
  }, []);

  const handleRefresh = () => {
    setRefreshing(true);
    loadAppointments();
  };

  const formatDate = (dateString: string) => {
    const date = new Date(dateString);
    return date.toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
    });
  };

  const formatTime = (dateString: string) => {
    const date = new Date(dateString);
    return date.toLocaleTimeString('en-US', {
      hour: 'numeric',
      minute: '2-digit',
    });
  };

  const getStatusDisplay = (status: string): 'upcoming' | 'completed' | 'cancelled' => {
    if (status === 'completed') return 'completed';
    if (status === 'cancelled' || status === 'no_show') return 'cancelled';
    return 'upcoming';
  };

  if (loading) {
    return (
      <SafeAreaView className="flex-1 bg-background">
        <Header
          title="My Appointments"
          showBack
          rightActions={
            <Button
              variant="text"
              size="sm"
              onPress={() => router.push('/appointments/book')}
            >
              + New
            </Button>
          }
        />
        <View className="flex-1 items-center justify-center">
          <Loader />
        </View>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView className="flex-1 bg-background">
      <Header
        title="My Appointments"
        showBack
        rightActions={
          <Button
            variant="text"
            size="sm"
            onPress={() => router.push('/appointments/book')}
          >
            + New
          </Button>
        }
      />
      {error && (
        <View className="mx-6 mt-4 p-4 bg-error/10 rounded-lg">
          <Text className="text-error text-sm">{error}</Text>
        </View>
      )}
      {appointments.length > 0 ? (
        <FlatList
          data={appointments}
          keyExtractor={(item) => item.id}
          renderItem={({ item }) => (
            <View className="px-6">
              <AppointmentCard
                date={formatDate(item.scheduled_at)}
                time={formatTime(item.scheduled_at)}
                doctorName={`Dr. ${item.doctor_id}`} // Will be replaced with actual doctor name
                specialty={item.reason}
                status={getStatusDisplay(item.status)}
                onPress={() => router.push(`/appointments/${item.id}`)}
              />
            </View>
          )}
          contentContainerStyle={{ paddingVertical: 8 }}
          showsVerticalScrollIndicator={false}
          refreshControl={
            <RefreshControl refreshing={refreshing} onRefresh={handleRefresh} />
          }
        />
      ) : (
        <EmptyState
          title="No Appointments"
          message="You don't have any appointments scheduled"
          actionLabel="Book Appointment"
          onActionPress={() => router.push('/appointments/book')}
        />
      )}
    </SafeAreaView>
  );
}
