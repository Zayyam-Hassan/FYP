import React, { useState, useEffect } from 'react';
import { View, FlatList, RefreshControl, Text } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useRouter } from 'expo-router';
import Header from '@/components/Header';
import SearchBar from '@/components/searchbar';
import PsychiatristCard from '@/components/Card/PsychiatristCard';
import EmptyState from '@/components/EmptyState';
import Loader from '@/components/Loader';
import { doctorsService, Doctor } from '@/services/doctors';

export default function PsychiatristListScreen() {
  const router = useRouter();
  const [searchQuery, setSearchQuery] = useState('');
  const [doctors, setDoctors] = useState<Doctor[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadDoctors = async () => {
    try {
      setError(null);
      const response = await doctorsService.getDoctors({
        search: searchQuery || undefined,
        page: 1,
        limit: 100,
      });
      setDoctors(response.items);
    } catch (err: any) {
      console.error('Error loading doctors:', err);
      setError(err.message || 'Failed to load doctors');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    loadDoctors();
  }, []);

  useEffect(() => {
    // Debounce search
    const timer = setTimeout(() => {
      if (searchQuery !== undefined) {
        loadDoctors();
      }
    }, 500);
    return () => clearTimeout(timer);
  }, [searchQuery]);

  const handleRefresh = () => {
    setRefreshing(true);
    loadDoctors();
  };

  if (loading && doctors.length === 0) {
    return (
      <SafeAreaView className="flex-1 bg-background">
        <Header title="Find Doctors" showBack />
        <View className="flex-1 items-center justify-center">
          <Loader />
        </View>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView className="flex-1 bg-background">
      <Header title="Find Doctors" showBack />
      <View className="flex-1">
        {/* Search Header */}
        <View className="px-6 pt-2 pb-4 bg-background">
          <SearchBar
            placeholder="Search by name or specialty..."
            value={searchQuery}
            onChangeText={setSearchQuery}
            onSearch={loadDoctors}
          />
        </View>

        {error && (
          <View className="mx-6 mb-4 p-4 bg-error/10 rounded-lg">
            <Text className="text-error text-sm">{error}</Text>
          </View>
        )}

        {/* Results */}
        {doctors.length > 0 ? (
          <FlatList
            data={doctors}
            keyExtractor={(item) => item.id}
            renderItem={({ item }) => (
              <View className="px-6">
                <PsychiatristCard
                  name={item.name}
                  specialty={item.specialization}
                  rating={4.5} // Mock rating for now
                  location={item.email || 'Location not specified'}
                  imageUrl={undefined}
                  availability="Available"
                  onPress={() => router.push(`/psychiatrist/${item.doctor_id}` as any)}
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
            title="No psychiatrists found"
            message="Try adjusting your search criteria"
            icon={<Text className="text-6xl">🔍</Text>}
          />
        )}
      </View>
    </SafeAreaView>
  );
}
