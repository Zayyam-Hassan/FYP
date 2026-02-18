import React, { useState } from 'react';
import { View, ScrollView, Text, KeyboardAvoidingView, Platform, TouchableOpacity } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useRouter } from 'expo-router';
import Button from '@/components/Button';
import Input from '@/components/Input';
import Header from '@/components/Header';
import Card from '@/components/Card';

export default function AssessmentScreen() {
  const router = useRouter();
  const [age, setAge] = useState('');
  const [gender, setGender] = useState('');
  const [height, setHeight] = useState('');
  const [weight, setWeight] = useState('');
  const [loading, setLoading] = useState(false);
  const [errors, setErrors] = useState<{
    age?: string;
    gender?: string;
    height?: string;
    weight?: string;
  }>({});

  const validateForm = () => {
    const newErrors: {
      age?: string;
      gender?: string;
      height?: string;
      weight?: string;
    } = {};

    if (!age) {
      newErrors.age = 'Age is required';
    } else if (isNaN(Number(age)) || Number(age) < 1 || Number(age) > 120) {
      newErrors.age = 'Please enter a valid age';
    }

    if (!gender) {
      newErrors.gender = 'Gender is required';
    }

    if (!height) {
      newErrors.height = 'Height is required';
    } else if (isNaN(Number(height)) || Number(height) < 50 || Number(height) > 250) {
      newErrors.height = 'Please enter a valid height (50-250 cm)';
    }

    if (!weight) {
      newErrors.weight = 'Weight is required';
    } else if (isNaN(Number(weight)) || Number(weight) < 20 || Number(weight) > 300) {
      newErrors.weight = 'Please enter a valid weight (20-300 kg)';
    }

    if (Object.keys(newErrors).length > 0) {
      setErrors(newErrors);
      return false;
    }

    setErrors({});
    return true;
  };

  const handleSubmit = () => {
    if (!validateForm()) {
      return;
    }

    setLoading(true);
    
    // Simulate form submission
    setTimeout(() => {
      setLoading(false);
      // Navigate to chatbot after successful submission
      router.push('/chatbot' as any);
    }, 1500);
  };

  return (
    <SafeAreaView className="flex-1 bg-background">
      <Header title="Health Assessment" showBack={false} />
      <KeyboardAvoidingView
        behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
        className="flex-1"
      >
        <ScrollView
          contentContainerStyle={{ paddingBottom: 20 }}
          keyboardShouldPersistTaps="handled"
          showsVerticalScrollIndicator={false}
        >
          <View className="px-6 pt-4">
            {/* Header Section */}
            <View className="mb-6">
              <Text className="text-2xl font-bold text-text mb-2">
                Tell us about yourself
              </Text>
              <Text className="text-base text-text-secondary">
                Help us provide personalized health recommendations
              </Text>
            </View>

            {/* Form Card */}
            <Card className="mb-6">
              <View className="mb-6">
                <Input
                  type="number"
                  label="Age"
                  placeholder="Enter your age"
                  value={age}
                  onChangeText={setAge}
                  error={errors.age}
                  required
                />

                <View className="mb-4">
                  <Text className="text-sm font-medium text-text mb-2">
                    Gender <Text className="text-error">*</Text>
                  </Text>
                  <View className="flex-row flex-wrap gap-2">
                    {['Male', 'Female', 'Other', 'Prefer not to say'].map((option) => (
                      <TouchableOpacity
                        key={option}
                        onPress={() => {
                          setGender(option);
                          if (errors.gender) {
                            setErrors({ ...errors, gender: undefined });
                          }
                        }}
                        className={`px-4 py-3 rounded-lg border-2 ${
                          gender === option
                            ? 'border-primary bg-primary/10'
                            : 'border-border bg-background'
                        }`}
                      >
                        <Text
                          className={`text-sm font-medium ${
                            gender === option ? 'text-primary' : 'text-text'
                          }`}
                        >
                          {option}
                        </Text>
                      </TouchableOpacity>
                    ))}
                  </View>
                  {errors.gender && (
                    <Text className="text-error text-sm mt-1">{errors.gender}</Text>
                  )}
                </View>

                <Input
                  type="number"
                  label="Height (cm)"
                  placeholder="Enter your height in cm"
                  value={height}
                  onChangeText={setHeight}
                  error={errors.height}
                  required
                  helperText="Example: 175"
                />

                <Input
                  type="number"
                  label="Weight (kg)"
                  placeholder="Enter your weight in kg"
                  value={weight}
                  onChangeText={setWeight}
                  error={errors.weight}
                  required
                  helperText="Example: 70"
                />
              </View>

              <Button
                onPress={handleSubmit}
                loading={loading}
                fullWidth
                size="lg"
              >
                Continue to Chat
              </Button>
            </Card>

            {/* Info Section */}
            <Card className="bg-primary/5 border border-primary/20">
              <View className="flex-row items-start">
                <Text className="text-2xl mr-3">ℹ️</Text>
                <View className="flex-1">
                  <Text className="text-sm font-semibold text-text mb-1">
                    Your Privacy Matters
                  </Text>
                  <Text className="text-xs text-text-secondary leading-5">
                    All information provided is kept confidential and used solely to provide you with personalized health recommendations.
                  </Text>
                </View>
              </View>
            </Card>
          </View>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

