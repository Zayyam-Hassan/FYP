import React, { useState, useEffect } from 'react';
import { View, ScrollView, Text, Alert } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useLocalSearchParams, useRouter } from 'expo-router';
import Header from '@/components/Header';
import Card from '@/components/Card';
import Avatar from '@/components/Avatar';
import Badge from '@/components/Badge';
import Button from '@/components/Button';
import Loader from '@/components/Loader';
import { appointmentsService, Appointment } from '@/services/appointments';
import { doctorsService } from '@/services/doctors';

export default function AppointmentDetailsScreen() {
  const { id } = useLocalSearchParams();
  const router = useRouter();
  const [appointment, setAppointment] = useState<Appointment | null>(null);
  const [doctor, setDoctor] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadAppointment();
  }, [id]);

  const loadAppointment = async () => {
    try {
      setLoading(true);
      setError(null);
      const appointmentData = await appointmentsService.getAppointment(id as string);
      setAppointment(appointmentData);
      
      // Load doctor info
      try {
        const doctorData = await doctorsService.getDoctor(appointmentData.doctor_id);
        setDoctor(doctorData);
      } catch (err) {
        console.error('Error loading doctor:', err);
      }
    } catch (err: any) {
      console.error('Error loading appointment:', err);
      setError(err.message || 'Failed to load appointment');
    } finally {
      setLoading(false);
    }
  };

  const formatDate = (dateString: string) => {
    const date = new Date(dateString);
    return date.toLocaleDateString('en-US', {
      weekday: 'long',
      month: 'long',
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

  const getStatusVariant = (status: string): 'success' | 'warning' | 'error' => {
    if (status === 'completed') return 'success';
    if (status === 'cancelled' || status === 'no_show') return 'error';
    return 'warning';
  };

  if (loading) {
    return (
      <SafeAreaView className="flex-1 bg-background">
        <Header title="Appointment Details" showBack />
        <View className="flex-1 items-center justify-center">
          <Loader />
        </View>
      </SafeAreaView>
    );
  }

  if (error || !appointment) {
    return (
      <SafeAreaView className="flex-1 bg-background">
        <Header title="Appointment Details" showBack />
        <View className="flex-1 items-center justify-center px-6">
          <Text className="text-base text-text-secondary text-center mb-4">
            {error || 'Appointment not found'}
          </Text>
          <Button variant="outline" onPress={() => router.back()}>
            Go Back
          </Button>
        </View>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView className="flex-1 bg-background">
      <Header title="Appointment Details" showBack />
      <ScrollView
        contentContainerStyle={{ paddingBottom: 20 }}
        showsVerticalScrollIndicator={false}
      >
        <View className="px-6 pt-4">
          {/* Appointment Status */}
          <Card className="mb-4">
            <View className="flex-row items-center justify-between mb-4">
              <Text className="text-lg font-bold text-text">Appointment</Text>
              <Badge variant={getStatusVariant(appointment.status)} size="md">
                {appointment.status.toUpperCase()}
              </Badge>
            </View>
            <View className="border-t border-border pt-4">
              <View className="mb-3">
                <Text className="text-sm text-text-secondary mb-1">Date</Text>
                <Text className="text-base font-semibold text-text">
                  {formatDate(appointment.scheduled_at)}
                </Text>
              </View>
              <View className="mb-3">
                <Text className="text-sm text-text-secondary mb-1">Time</Text>
                <Text className="text-base font-semibold text-text">
                  {formatTime(appointment.scheduled_at)}
                </Text>
              </View>
            </View>
          </Card>

          {/* Doctor Info */}
          {doctor && (
            <Card className="mb-4">
              <Text className="text-base font-semibold text-text mb-3">Doctor</Text>
              <View className="flex-row items-center">
                <Avatar name={doctor.name} size="md" className="mr-4" />
                <View className="flex-1">
                  <Text className="text-base font-semibold text-text mb-1">
                    {doctor.name}
                  </Text>
                  <Text className="text-sm text-text-secondary">
                    {doctor.specialization}
                  </Text>
                </View>
              </View>
            </Card>
          )}

          {/* Reason */}
          <Card className="mb-4">
            <Text className="text-base font-semibold text-text mb-3">Reason</Text>
            <Text className="text-base text-text-secondary">
              {appointment.reason}
            </Text>
          </Card>

          {/* Notes */}
          {appointment.notes && (
            <Card className="mb-4">
              <Text className="text-base font-semibold text-text mb-3">Notes</Text>
              <Text className="text-base text-text-secondary">
                {appointment.notes}
              </Text>
            </Card>
          )}

          {/* Actions */}
          {appointment.status === 'scheduled' && (
            <View className="flex-row gap-3">
              <Button
                variant="outline"
                onPress={async () => {
                  try {
                    await appointmentsService.updateAppointment(appointment.id, {
                      status: 'cancelled',
                    });
                    Alert.alert('Success', 'Appointment cancelled');
                    loadAppointment();
                  } catch (error: any) {
                    Alert.alert('Error', error.message || 'Failed to cancel appointment');
                  }
                }}
                className="flex-1"
              >
                Cancel
              </Button>
              <Button
                variant="primary"
                onPress={async () => {
                  try {
                    await appointmentsService.updateAppointment(appointment.id, {
                      status: 'completed',
                    });
                    Alert.alert('Success', 'Appointment marked as completed');
                    loadAppointment();
                  } catch (error: any) {
                    Alert.alert('Error', error.message || 'Failed to update appointment');
                  }
                }}
                className="flex-1"
              >
                Mark Complete
              </Button>
            </View>
          )}
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}
