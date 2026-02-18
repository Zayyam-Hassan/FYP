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
import { doctorsService, Doctor } from '@/services/doctors';

export default function PsychiatristDetailsScreen() {
  const router = useRouter();
  const { id } = useLocalSearchParams();
  const [doctor, setDoctor] = useState<Doctor | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadDoctor();
  }, [id]);

  const loadDoctor = async () => {
    try {
      setLoading(true);
      setError(null);
      const doctorData = await doctorsService.getDoctor(id as string);
      setDoctor(doctorData);
    } catch (err: any) {
      console.error('Error loading doctor:', err);
      setError(err.message || 'Failed to load doctor');
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <SafeAreaView className="flex-1 bg-background">
        <Header title="Doctor Profile" showBack />
        <View className="flex-1 items-center justify-center">
          <Loader />
        </View>
      </SafeAreaView>
    );
  }

  if (error || !doctor) {
    return (
      <SafeAreaView className="flex-1 bg-background">
        <Header title="Doctor Profile" showBack />
        <View className="flex-1 items-center justify-center px-6">
          <Text className="text-base text-text-secondary text-center mb-4">
            {error || 'Doctor not found'}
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
      <Header title="Doctor Profile" showBack />
      <ScrollView
        contentContainerStyle={{ paddingBottom: 20 }}
        showsVerticalScrollIndicator={false}
      >
        <View className="px-6 pt-4">
          {/* Profile Header */}
          <Card className="mb-4">
            <View className="items-center mb-4">
              <Avatar name={doctor.name} size="xl" className="mb-4" />
              <Text className="text-2xl font-bold text-text mb-2">
                {doctor.name}
              </Text>
              <Text className="text-base text-text-secondary mb-2">
                {doctor.specialization}
              </Text>
              <Badge variant="success">Available</Badge>
            </View>
          </Card>

          {/* Contact Info */}
          <Card className="mb-4">
            <Text className="text-base font-semibold text-text mb-3">Contact</Text>
            {doctor.email && (
              <View className="mb-2">
                <Text className="text-sm text-text-secondary mb-1">Email</Text>
                <Text className="text-base text-text">{doctor.email}</Text>
              </View>
            )}
            {doctor.phone && (
              <View>
                <Text className="text-sm text-text-secondary mb-1">Phone</Text>
                <Text className="text-base text-text">{doctor.phone}</Text>
              </View>
            )}
          </Card>

          {/* Action Buttons */}
          <Button
            onPress={() => router.push(`/appointments/book?doctor_id=${doctor.doctor_id}` as any)}
            fullWidth
            className="mb-3"
          >
            Book Appointment
          </Button>
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}
