import React, { useState, useEffect } from 'react';
import { View, ScrollView, Text, TouchableOpacity, KeyboardAvoidingView, Platform, TextInput, Alert } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useRouter, useLocalSearchParams } from 'expo-router';
import Header from '@/components/Header';
import Button from '@/components/Button';
import Card from '@/components/Card';
import Avatar from '@/components/Avatar';
import Loader from '@/components/Loader';
import { appointmentsService } from '@/services/appointments';
import { doctorsService, Doctor } from '@/services/doctors';
import { patientsService } from '@/services/patients';

export default function BookAppointmentScreen() {
  const router = useRouter();
  const { doctor_id, patient_id } = useLocalSearchParams();
  const [selectedDate, setSelectedDate] = useState('');
  const [selectedTime, setSelectedTime] = useState('');
  const [reason, setReason] = useState('');
  const [loading, setLoading] = useState(false);
  const [doctor, setDoctor] = useState<Doctor | null>(null);
  const [patients, setPatients] = useState<any[]>([]);
  const [selectedPatientId, setSelectedPatientId] = useState<string>(patient_id as string || '');

  useEffect(() => {
    loadDoctor();
    loadPatients();
  }, [doctor_id]);

  const loadDoctor = async () => {
    if (!doctor_id) return;
    try {
      const doctorData = await doctorsService.getDoctor(doctor_id as string);
      setDoctor(doctorData);
    } catch (error: any) {
      console.error('Error loading doctor:', error);
      Alert.alert('Error', 'Failed to load doctor information');
    }
  };

  const loadPatients = async () => {
    try {
      const response = await patientsService.getPatients({ limit: 100 });
      setPatients(response.items);
      if (response.items.length > 0 && !selectedPatientId) {
        setSelectedPatientId(response.items[0].patient_id);
      }
    } catch (error: any) {
      console.error('Error loading patients:', error);
    }
  };

  // Generate date options (next 7 days)
  const getDateOptions = () => {
    const dates = [];
    const today = new Date();
    for (let i = 0; i < 7; i++) {
      const date = new Date(today);
      date.setDate(today.getDate() + i);
      const dayName = date.toLocaleDateString('en-US', { weekday: 'short' });
      const dayNumber = date.getDate();
      const monthName = date.toLocaleDateString('en-US', { month: 'short' });
      dates.push({
        label: `${dayName}, ${monthName} ${dayNumber}`,
        value: date.toISOString().split('T')[0],
      });
    }
    return dates;
  };

  const dateOptions = getDateOptions();

  const timeSlots = [
    '9:00 AM', '10:00 AM', '11:00 AM', '12:00 PM',
    '1:00 PM', '2:00 PM', '3:00 PM', '4:00 PM',
  ];

  const handleBook = async () => {
    if (!selectedDate || !selectedTime || !reason || !selectedPatientId || !doctor_id) {
      Alert.alert('Error', 'Please fill in all required fields');
      return;
    }

    setLoading(true);

    try {
      // Combine date and time into ISO datetime string
      const [hours, minutes, period] = selectedTime.replace(' AM', '').replace(' PM', '').split(':');
      let hour24 = parseInt(hours, 10);
      if (period === 'PM' && hour24 !== 12) hour24 += 12;
      if (period === 'AM' && hour24 === 12) hour24 = 0;

      const scheduledDateTime = new Date(`${selectedDate}T${hour24.toString().padStart(2, '0')}:${minutes}:00`);
      const isoString = scheduledDateTime.toISOString();

      await appointmentsService.createAppointment({
        patient_id: selectedPatientId,
        doctor_id: doctor_id as string,
        scheduled_at: isoString,
        reason: reason,
        status: 'scheduled',
      });

      Alert.alert('Success', 'Appointment booked successfully', [
        { text: 'OK', onPress: () => router.back() },
      ]);
    } catch (error: any) {
      console.error('Error booking appointment:', error);
      Alert.alert('Error', error.message || 'Failed to book appointment. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  if (!doctor && doctor_id) {
    return (
      <SafeAreaView className="flex-1 bg-background">
        <Header title="Book Appointment" showBack />
        <View className="flex-1 items-center justify-center">
          <Loader />
        </View>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView className="flex-1 bg-background" edges={['top']}>
      <Header title="Book Appointment" showBack />
      <KeyboardAvoidingView
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
        style={{ flex: 1 }}
        keyboardVerticalOffset={Platform.OS === 'ios' ? 0 : 0}
      >
        <ScrollView
          contentContainerStyle={{ paddingBottom: 40, paddingTop: 8 }}
          keyboardShouldPersistTaps="handled"
          showsVerticalScrollIndicator={false}
        >
          {/* Doctor Info */}
          {doctor && (
            <View className="px-6 py-4">
              <Card>
                <View className="flex-row items-center">
                  <Avatar name={doctor.name} size="lg" className="mr-4" />
                  <View className="flex-1">
                    <Text className="text-lg font-semibold text-text mb-1">
                      {doctor.name}
                    </Text>
                    <Text className="text-sm text-text-secondary mb-1">
                      {doctor.specialization}
                    </Text>
                  </View>
                </View>
              </Card>
            </View>
          )}

          {/* Patient Selection */}
          {patients.length > 0 && (
            <View className="px-6 mb-4">
              <Text className="text-base font-semibold text-text mb-3">
                Select Patient
              </Text>
              <View className="flex-row flex-wrap">
                {patients.map((patient) => (
                  <TouchableOpacity
                    key={patient.id}
                    onPress={() => setSelectedPatientId(patient.patient_id)}
                    className={`mr-2 mb-2 px-4 py-3 rounded-xl border-2 shadow-sm ${
                      selectedPatientId === patient.patient_id
                        ? 'border-primary bg-primary/10 shadow-md'
                        : 'border-border bg-background'
                    }`}
                    activeOpacity={0.7}
                  >
                    <Text
                      className={`text-sm font-semibold ${
                        selectedPatientId === patient.patient_id ? 'text-primary' : 'text-text'
                      }`}
                    >
                      {patient.patient_id}
                    </Text>
                  </TouchableOpacity>
                ))}
              </View>
            </View>
          )}

          {/* Date Selection */}
          <View className="px-6 mb-4">
            <Text className="text-base font-semibold text-text mb-3">
              Select Date
            </Text>
            <View className="flex-row flex-wrap">
              {dateOptions.map((date) => (
                <TouchableOpacity
                  key={date.value}
                  onPress={() => setSelectedDate(date.value)}
                  className={`mr-2 mb-2 px-4 py-3 rounded-xl border-2 shadow-sm ${
                    selectedDate === date.value
                      ? 'border-primary bg-primary/10 shadow-md'
                      : 'border-border bg-background'
                  }`}
                  activeOpacity={0.7}
                >
                  <Text
                    className={`text-sm font-semibold ${
                      selectedDate === date.value ? 'text-primary' : 'text-text'
                    }`}
                  >
                    {date.label}
                  </Text>
                </TouchableOpacity>
              ))}
            </View>
          </View>

          {/* Time Slots */}
          <View className="px-6 mb-4">
            <Text className="text-base font-semibold text-text mb-3">
              Select Time
            </Text>
            <View className="flex-row flex-wrap">
              {timeSlots.map((time) => (
                <TouchableOpacity
                  key={time}
                  onPress={() => setSelectedTime(time)}
                  className={`mr-2 mb-2 px-4 py-3 rounded-xl border-2 shadow-sm ${
                    selectedTime === time
                      ? 'border-primary bg-primary/10 shadow-md'
                      : 'border-border bg-background'
                  }`}
                  activeOpacity={0.7}
                >
                  <Text
                    className={`text-sm font-semibold ${
                      selectedTime === time ? 'text-primary' : 'text-text'
                    }`}
                  >
                    {time}
                  </Text>
                </TouchableOpacity>
              ))}
            </View>
          </View>

          {/* Reason */}
          <View className="px-6 mb-6">
            <View className="mb-4">
              <Text className="text-sm font-medium text-text mb-2">
                Reason for Visit <Text className="text-error">*</Text>
              </Text>
              <View className="flex-row items-start border-2 border-border rounded-xl px-4 py-3 bg-background shadow-sm">
                <TextInput
                  className="flex-1 text-base text-text"
                  placeholder="Briefly describe your reason for the appointment"
                  placeholderTextColor="#9CA3AF"
                  value={reason}
                  onChangeText={setReason}
                  multiline
                  numberOfLines={4}
                  textAlignVertical="top"
                  returnKeyType="done"
                />
              </View>
            </View>
          </View>

          {/* Book Button */}
          <View className="px-6">
            <Button
              onPress={handleBook}
              loading={loading}
              disabled={!selectedDate || !selectedTime || !reason || !selectedPatientId}
              fullWidth
            >
              Book Appointment
            </Button>
          </View>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}
