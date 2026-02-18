import React, { useState, useEffect } from 'react';
import { View, ScrollView, Text, TouchableOpacity, RefreshControl, Image, FlatList } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useRouter } from 'expo-router';
import SearchBar from '@/components/searchbar';
import SectionHeader from '@/components/SectionHeader';
import Card from '@/components/Card';
import AppointmentCard from '@/components/Card/AppointmentCard';
import Loader from '@/components/Loader';
import { appointmentsService, Appointment } from '@/services/appointments';
import { doctorsService, Doctor } from '@/services/doctors';
import { images } from '@/constants/images';

export default function HomeScreen() {
  const router = useRouter();
  const [upcomingAppointments, setUpcomingAppointments] = useState<Appointment[]>([]);
  const [popularDoctors, setPopularDoctors] = useState<Doctor[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const loadAppointments = async () => {
    try {
      const response = await appointmentsService.getAppointments({
        status: 'scheduled',
        page: 1,
        limit: 5, // Show only 5 upcoming
      });
      setUpcomingAppointments(response.items);
    } catch (error) {
      console.error('Error loading appointments:', error);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  const loadPopularDoctors = async () => {
    try {
      const response = await doctorsService.getDoctors({
        page: 1,
        limit: 10,
      });
      setPopularDoctors(response.items.slice(0, 5)); // Show top 5
    } catch (error) {
      console.error('Error loading doctors:', error);
    }
  };

  useEffect(() => {
    loadAppointments();
    loadPopularDoctors();
  }, []);

  const handleRefresh = () => {
    setRefreshing(true);
    loadAppointments();
    loadPopularDoctors();
  };

  const formatDate = (dateString: string) => {
    const date = new Date(dateString);
    const day = date.getDate();
    const month = date.toLocaleDateString('en-US', { month: 'short' });
    const weekday = date.toLocaleDateString('en-US', { weekday: 'long' });
    return `${day} ${month}, ${weekday}`;
  };

  const formatTime = (dateString: string) => {
    const date = new Date(dateString);
    return date.toLocaleTimeString('en-US', {
      hour: 'numeric',
      minute: '2-digit',
    });
  };

  const quickActions = [
    { id: '1', title: 'Book Appointment', icon: '📅', route: '/appointments/book' },
    { id: '2', title: 'Find Doctor', icon: '🔍', route: '/psychiatrist' },
    { id: '3', title: 'View Reports', icon: '📄', route: '/reports' },
    { id: '4', title: 'Chat Support', icon: '💬', route: '/chatbot' },
    { id: '5', title: 'Risk Prediction', icon: '⚠️', route: '/risk' },
    { id: '6', title: 'Patients', icon: '👤', route: '/patients' },
    { id: '7', title: 'Medications', icon: '💊', route: '/medications' },
    { id: '8', title: 'Compatibility', icon: '🔬', route: '/compatibility' },
  ];

  return (
    <SafeAreaView className="flex-1 bg-background">
      <ScrollView
        className="flex-1"
        showsVerticalScrollIndicator={false}
        contentContainerStyle={{ paddingBottom: 20 }}
        refreshControl={
          <RefreshControl refreshing={refreshing} onRefresh={handleRefresh} />
        }
      >
        {/* Personalized Header Banner */}
        <View className="bg-primary rounded-b-3xl px-6 pt-6 pb-8 mb-4">
          <View className="flex-row justify-between items-center mb-4">
            <View className="flex-row items-center flex-1">
              <View className="w-12 h-12 bg-white/20 rounded-full items-center justify-center mr-3">
                <Text className="text-2xl">👤</Text>
              </View>
              <View className="flex-1">
                <Text className="text-sm text-white/80 mb-1">Good Morning</Text>
                <Text className="text-xl font-bold text-white">Hello User!</Text>
              </View>
            </View>
            <TouchableOpacity 
              onPress={() => router.push('/notifications')}
              className="ml-4"
            >
              <View className="w-10 h-10 bg-white/20 rounded-full items-center justify-center">
                <Text className="text-xl">🔔</Text>
              </View>
            </TouchableOpacity>
          </View>

          {/* Search Bar */}
          <View className="flex-row items-center gap-3">
            <View className="flex-1">
              <SearchBar placeholder="Search" />
            </View>
            <TouchableOpacity className="w-12 h-12 bg-white/20 rounded-xl items-center justify-center">
              <Text className="text-lg">⇅</Text>
            </TouchableOpacity>
          </View>
        </View>

        {/* Welcome to HealthSage Card */}
        <View className="px-6 mb-6">
          <Card className="overflow-hidden p-0">
            <View className="flex-row items-center p-6">
              <View className="flex-1 mr-4">
                <View className="bg-primary px-4 py-2 rounded-lg self-start mb-3">
                  <Text className="text-white font-bold text-lg">WELCOME</Text>
                </View>
                <Text className="text-2xl font-bold text-text mb-2">TO HEALTHSAGE</Text>
                <Text className="text-sm text-text-secondary">Hope You Are Feeling Well</Text>
              </View>
              <View className="w-32 h-32 overflow-hidden rounded-xl" style={{ width: 128, height: 128 }}>
                <Image
                  source={images.helpingImage1}
                  style={{ width: '100%', height: '100%' }}
                  resizeMode="contain"
                />
              </View>
            </View>
          </Card>
        </View>

        {/* Book Appointment Section */}
        <View className="px-6 mb-6">
          <Text className="text-xl font-bold text-text text-center mb-4">Book Appointment</Text>
          <Card className="overflow-hidden p-0">
            <View className="flex-row items-center p-6">
              <View className="flex-1 mr-4">
                <Text className="text-2xl font-bold text-primary mb-2">YOUR HEALTH WELLBEING</Text>
                <Text className="text-sm text-text-secondary mb-4">Find and book consultations with verified doctors</Text>
                <TouchableOpacity
                  onPress={() => router.push('/psychiatrist' as any)}
                  className="bg-white border-2 border-primary rounded-full px-4 py-2 flex-row items-center self-start"
                  activeOpacity={0.7}
                >
                  <Text className="text-primary font-semibold mr-2">🔍</Text>
                  <Text className="text-primary font-semibold">Doctor Hunt</Text>
                </TouchableOpacity>
              </View>
              <View className="w-28 h-28 overflow-hidden rounded-xl" style={{ width: 112, height: 112 }}>
                <Image
                  source={images.helpingImage2}
                  style={{ width: '100%', height: '100%' }}
                  resizeMode="contain"
                />
              </View>
            </View>
          </Card>
        </View>

        {/* Quick Actions - Redesigned */}
        <View className="px-6 mb-6">
          <SectionHeader title="Quick Actions" />
          <View className="flex-row flex-wrap justify-between">
            {quickActions.slice(0, 6).map((action) => (
              <TouchableOpacity
                key={action.id}
                onPress={() => router.push(action.route as any)}
                className="w-[31%] mb-3"
                activeOpacity={0.7}
              >
                <Card className="items-center py-4 bg-white border border-primary/20 shadow-sm">
                  <View className="w-12 h-12 bg-primary/15 rounded-full items-center justify-center mb-2">
                    <Text className="text-2xl">{action.icon}</Text>
                  </View>
                  <Text className="text-xs font-semibold text-text text-center px-1" numberOfLines={2}>
                    {action.title}
                  </Text>
                </Card>
              </TouchableOpacity>
            ))}
          </View>
        </View>

        {/* Popular Doctors */}
        {popularDoctors.length > 0 && (
          <View className="mb-6">
            <View className="px-6 flex-row justify-between items-center mb-4">
              <Text className="text-xl font-bold text-text">Popular Doctors</Text>
              <TouchableOpacity onPress={() => router.push('/psychiatrist' as any)}>
                <Text className="text-sm text-primary font-medium">View All</Text>
              </TouchableOpacity>
            </View>
            <FlatList
              data={popularDoctors}
              horizontal
              showsHorizontalScrollIndicator={false}
              contentContainerStyle={{ paddingHorizontal: 24, paddingRight: 24 }}
              keyExtractor={(item) => item.id}
              renderItem={({ item, index }) => (
                <View className="mr-4" style={{ width: 160 }}>
                  <TouchableOpacity
                    onPress={() => router.push(`/psychiatrist/${item.doctor_id}` as any)}
                    activeOpacity={0.7}
                  >
                    <Card className={`${index === 1 ? 'bg-primary' : 'bg-white'} items-center py-4 border border-primary/20`}>
                      <View className="absolute top-2 left-2">
                        <Text className="text-lg">{index === 1 ? '❤️' : '🤍'}</Text>
                      </View>
                      <View className="absolute top-2 right-2 flex-row items-center">
                        <Text className="text-yellow-500 mr-1">⭐</Text>
                        <Text className={`text-xs font-semibold ${index === 1 ? 'text-white' : 'text-text'}`}>3.0</Text>
                      </View>
                      <View className="w-20 h-20 bg-white/20 rounded-full items-center justify-center mb-3 mt-4">
                        <Text className="text-4xl">👨‍⚕️</Text>
                      </View>
                      <Text className={`font-bold text-base mb-2 ${index === 1 ? 'text-white' : 'text-text'}`}>
                        {item.name}
                      </Text>
                      <Text className={`text-sm ${index === 1 ? 'text-white' : 'text-success'}`}>
                        Available
                      </Text>
                    </Card>
                  </TouchableOpacity>
                </View>
              )}
            />
          </View>
        )}

        {/* Upcoming Appointments */}
        <View className="px-6 mb-6">
          <View className="flex-row justify-between items-center mb-4">
            <Text className="text-xl font-bold text-text">Upcoming Appointments</Text>
            <TouchableOpacity onPress={() => router.push('/appointments' as any)}>
              <Text className="text-sm text-primary font-medium">View All</Text>
            </TouchableOpacity>
          </View>
          {loading ? (
            <View className="py-8">
              <Loader />
            </View>
          ) : upcomingAppointments.length > 0 ? (
            upcomingAppointments.slice(0, 1).map((appointment) => (
              <TouchableOpacity
                key={appointment.id}
                onPress={() => router.push(`/appointments/${appointment.id}` as any)}
                activeOpacity={0.9}
              >
                <Card className="bg-primary p-0 overflow-hidden mb-4 shadow-lg">
                  <View className="p-6">
                    <View className="flex-row items-start justify-between mb-4">
                      <View className="flex-row items-center flex-1">
                        <View className="w-20 h-20 bg-white/20 rounded-full items-center justify-center mr-4">
                          <Text className="text-4xl">👩‍⚕️</Text>
                        </View>
                        <View className="flex-1">
                          <Text className="text-2xl font-bold text-white mb-1">
                            {appointment.doctor_id ? `Dr. ${appointment.doctor_id}` : 'Dr. Ali Khan'}
                          </Text>
                          <Text className="text-base text-white/90">{appointment.reason || 'Endocrinologist'}</Text>
                        </View>
                      </View>
                      <TouchableOpacity className="w-10 h-10 bg-white rounded-full items-center justify-center">
                        <Text className="text-lg">📍</Text>
                      </TouchableOpacity>
                    </View>
                    <View className="flex-row items-center mb-4">
                      <View className="flex-row items-center mr-6">
                        <View className="w-8 h-8 bg-white/20 rounded-full items-center justify-center mr-2">
                          <Text className="text-sm">📅</Text>
                        </View>
                        <View>
                          <Text className="text-xs text-white/80 mb-1">Date</Text>
                          <Text className="text-sm font-semibold text-white">{formatDate(appointment.scheduled_at)}</Text>
                        </View>
                      </View>
                      <View className="flex-row items-center">
                        <View className="w-8 h-8 bg-white/20 rounded-full items-center justify-center mr-2">
                          <Text className="text-sm">🕐</Text>
                        </View>
                        <View>
                          <Text className="text-xs text-white/80 mb-1">Time</Text>
                          <Text className="text-sm font-semibold text-white">{formatTime(appointment.scheduled_at)}</Text>
                        </View>
                      </View>
                    </View>
                    <View className="flex-row gap-3">
                      <TouchableOpacity
                        className="flex-1 bg-white rounded-xl py-3 items-center"
                        onPress={(e) => {
                          e.stopPropagation();
                          // Handle reschedule
                        }}
                        activeOpacity={0.7}
                      >
                        <Text className="text-primary font-semibold">Re-Schedule</Text>
                      </TouchableOpacity>
                      <TouchableOpacity
                        className="flex-1 bg-white/20 rounded-xl py-3 items-center border border-white/30"
                        onPress={(e) => {
                          e.stopPropagation();
                          router.push(`/psychiatrist/${appointment.doctor_id}` as any);
                        }}
                        activeOpacity={0.7}
                      >
                        <Text className="text-white font-semibold">View Profile</Text>
                      </TouchableOpacity>
                    </View>
                  </View>
                </Card>
              </TouchableOpacity>
            ))
          ) : (
            <Card>
              <Text className="text-text-secondary text-center py-4">
                No upcoming appointments
              </Text>
            </Card>
          )}
        </View>

        {/* My Reports Section */}
        <View className="px-6 mb-24">
          <View className="bg-primary rounded-t-3xl px-6 py-4 mb-0">
            <Text className="text-xl font-bold text-white">My Reports</Text>
          </View>
          <Card className="rounded-t-none">
            <View className="flex-row items-center justify-between">
              <View className="flex-1 mr-4">
                <Text className="text-sm text-text-secondary leading-5">
                  Access and download your previous consultation reports, test results, and doctor notes anytime.
                </Text>
              </View>
              <TouchableOpacity
                onPress={() => router.push('/reports' as any)}
                className="w-16 h-16 bg-primary rounded-xl items-center justify-center shadow-md"
                activeOpacity={0.7}
              >
                <Text className="text-3xl text-white font-bold">↓</Text>
              </TouchableOpacity>
            </View>
          </Card>
        </View>

      </ScrollView>
    </SafeAreaView>
  );
}
