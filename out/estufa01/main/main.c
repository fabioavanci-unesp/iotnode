/*
 * estufa_01 — firmware gerado por iotnode a partir de estufa.node
 * modelo sha256:ffafb4f3cc7de1f9
 * NÃO EDITAR: altere o modelo e gere de novo.
 */
#include <stdbool.h>
#include <stdio.h>
#include <string.h>

#include "freertos/FreeRTOS.h"
#include "freertos/event_groups.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/task.h"

#include "driver/gpio.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_event.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_wifi.h"
#include "mqtt_client.h"
#include "nvs_flash.h"

static const char *TAG = "estufa_01";

#define MQTT_TOPIC         "estufa/01"
#define MQTT_QOS           1
#define PUBLISH_PERIOD_MS  10000

#define WIFI_CONNECTED_BIT BIT0
#define MQTT_CONNECTED_BIT BIT1

typedef enum {
    SENSOR_TEMPERATURA,
    SENSOR_PORTA,
    SENSOR_COUNT
} sensor_id_t;

typedef struct {
    sensor_id_t id;
    float value;
} sample_t;

static QueueHandle_t s_samples;          /* tarefas de sensor -> tarefa de controle */
static SemaphoreHandle_t s_state_lock;   /* protege s_last e s_valid */
static EventGroupHandle_t s_net_events;
static float s_last[SENSOR_COUNT];
static bool s_valid[SENSOR_COUNT];
static esp_mqtt_client_handle_t s_mqtt;
static adc_oneshot_unit_handle_t s_adc1;

/* ---------------------------------------------------------------- atuadores */
#define ACT_VENTILADOR_GPIO   GPIO_NUM_26
#define ACT_VENTILADOR_ACTIVE 1
#define ACT_SIRENE_GPIO   GPIO_NUM_25
#define ACT_SIRENE_ACTIVE 1

static void actuator_set(gpio_num_t gpio, int active_level, bool on)
{
    gpio_set_level(gpio, on ? active_level : !active_level);
}

/* ------------------------------------------------------- tarefas de sensor */
static void sensor_temperatura_task(void *arg)
{
    TickType_t last_wake = xTaskGetTickCount();
    for (;;) {
        int raw = 0;
        if (adc_oneshot_read(s_adc1, ADC_CHANNEL_4, &raw) == ESP_OK) {
            sample_t sample = { .id = SENSOR_TEMPERATURA, .value = raw * 0.0806f + (-50.0f) };
            xQueueSend(s_samples, &sample, 0);
        } else {
            ESP_LOGW(TAG, "falha na leitura de temperatura");
        }
        vTaskDelayUntil(&last_wake, pdMS_TO_TICKS(5000));
    }
}

static void sensor_porta_task(void *arg)
{
    TickType_t last_wake = xTaskGetTickCount();
    for (;;) {
        sample_t sample = { .id = SENSOR_PORTA, .value = (float)gpio_get_level(GPIO_NUM_27) };
        xQueueSend(s_samples, &sample, 0);
        vTaskDelayUntil(&last_wake, pdMS_TO_TICKS(1000));
    }
}

/* ------------------------------------------------------ tarefa de controle */
static void control_task(void *arg)
{
    sample_t sample;
    for (;;) {
        if (xQueueReceive(s_samples, &sample, portMAX_DELAY) != pdTRUE) {
            continue;
        }
        xSemaphoreTake(s_state_lock, portMAX_DELAY);
        s_last[sample.id] = sample.value;
        s_valid[sample.id] = true;
        xSemaphoreGive(s_state_lock);

        switch (sample.id) {
        case SENSOR_TEMPERATURA:
            /* regra ventilar: ventilador on quando temperatura > 30.0 */
            actuator_set(ACT_VENTILADOR_GPIO, ACT_VENTILADOR_ACTIVE, sample.value > 30.0f);
            break;
        case SENSOR_PORTA:
            /* regra alarmar: sirene on quando porta == 1.0 */
            actuator_set(ACT_SIRENE_GPIO, ACT_SIRENE_ACTIVE, sample.value == 1.0f);
            break;
        default:
            break;
        }
    }
}

/* ---------------------------------------------------- tarefa de publicação */
static void publish_task(void *arg)
{
    char payload[256];
    float value[SENSOR_COUNT];
    bool valid[SENSOR_COUNT];
    TickType_t last_wake = xTaskGetTickCount();

    for (;;) {
        vTaskDelayUntil(&last_wake, pdMS_TO_TICKS(PUBLISH_PERIOD_MS));
        if (!(xEventGroupGetBits(s_net_events) & MQTT_CONNECTED_BIT)) {
            continue;
        }
        xSemaphoreTake(s_state_lock, portMAX_DELAY);
        memcpy(value, s_last, sizeof(value));
        memcpy(valid, s_valid, sizeof(valid));
        xSemaphoreGive(s_state_lock);

        if (!(valid[SENSOR_TEMPERATURA] && valid[SENSOR_PORTA])) {
            continue;
        }
        int len = snprintf(payload, sizeof(payload), "{\"temperatura\":%.2f,\"porta\":%d}",
                           (double)value[SENSOR_TEMPERATURA],
                           (int)value[SENSOR_PORTA]);
        if (len > 0 && len < (int)sizeof(payload)) {
            esp_mqtt_client_publish(s_mqtt, MQTT_TOPIC, payload, len, MQTT_QOS, 0);
        }
    }
}

/* -------------------------------------------------------------------- rede */
static void mqtt_event_handler(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    if (id == MQTT_EVENT_CONNECTED) {
        xEventGroupSetBits(s_net_events, MQTT_CONNECTED_BIT);
        ESP_LOGI(TAG, "MQTT conectado");
    } else if (id == MQTT_EVENT_DISCONNECTED) {
        xEventGroupClearBits(s_net_events, MQTT_CONNECTED_BIT);
        ESP_LOGW(TAG, "MQTT desconectado");
    }
}

static void net_event_handler(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    if (base == WIFI_EVENT && id == WIFI_EVENT_STA_START) {
        esp_wifi_connect();
    } else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) {
        xEventGroupClearBits(s_net_events, WIFI_CONNECTED_BIT);
        ESP_LOGW(TAG, "Wi-Fi caiu; reconectando");
        esp_wifi_connect();
    } else if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
        if (!(xEventGroupGetBits(s_net_events) & WIFI_CONNECTED_BIT)) {
            xEventGroupSetBits(s_net_events, WIFI_CONNECTED_BIT);
            ESP_LOGI(TAG, "Wi-Fi conectado");
        }
    }
}

static void net_init(void)
{
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    esp_netif_create_default_wifi_sta();

    wifi_init_config_t init_cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&init_cfg));
    ESP_ERROR_CHECK(esp_event_handler_instance_register(WIFI_EVENT, ESP_EVENT_ANY_ID,
                                                        net_event_handler, NULL, NULL));
    ESP_ERROR_CHECK(esp_event_handler_instance_register(IP_EVENT, IP_EVENT_STA_GOT_IP,
                                                        net_event_handler, NULL, NULL));

    /* Credenciais vêm do menuconfig (Kconfig.projbuild), nunca do modelo. */
    wifi_config_t wifi_cfg = {
        .sta = {
            .ssid = CONFIG_NODE_WIFI_SSID,
            .password = CONFIG_NODE_WIFI_PASSWORD,
        },
    };
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA, &wifi_cfg));
    ESP_ERROR_CHECK(esp_wifi_start());

    /* O cliente MQTT tenta de novo sozinho até a rede subir. */
    esp_mqtt_client_config_t mqtt_cfg = {
        .broker.address.uri = CONFIG_NODE_MQTT_BROKER_URI,
    };
    s_mqtt = esp_mqtt_client_init(&mqtt_cfg);
    ESP_ERROR_CHECK(esp_mqtt_client_register_event(s_mqtt, ESP_EVENT_ANY_ID, mqtt_event_handler, NULL));
    ESP_ERROR_CHECK(esp_mqtt_client_start(s_mqtt));
}

/* ------------------------------------------------------------- periféricos */
static void io_init(void)
{
    gpio_config_t in_porta = {
        .pin_bit_mask = 1ULL << 27,
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_ENABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    ESP_ERROR_CHECK(gpio_config(&in_porta));

    gpio_config_t out_ventilador = {
        .pin_bit_mask = 1ULL << 26,
        .mode = GPIO_MODE_OUTPUT,
        .pull_up_en = GPIO_PULLUP_DISABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    ESP_ERROR_CHECK(gpio_config(&out_ventilador));
    actuator_set(ACT_VENTILADOR_GPIO, ACT_VENTILADOR_ACTIVE, false);

    gpio_config_t out_sirene = {
        .pin_bit_mask = 1ULL << 25,
        .mode = GPIO_MODE_OUTPUT,
        .pull_up_en = GPIO_PULLUP_DISABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    ESP_ERROR_CHECK(gpio_config(&out_sirene));
    actuator_set(ACT_SIRENE_GPIO, ACT_SIRENE_ACTIVE, false);

    adc_oneshot_unit_init_cfg_t unit_cfg = { .unit_id = ADC_UNIT_1 };
    ESP_ERROR_CHECK(adc_oneshot_new_unit(&unit_cfg, &s_adc1));
    adc_oneshot_chan_cfg_t chan_cfg = { .atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_DEFAULT };
    ESP_ERROR_CHECK(adc_oneshot_config_channel(s_adc1, ADC_CHANNEL_4, &chan_cfg)); /* GPIO 32 */
}

void app_main(void)
{
    esp_err_t err = nvs_flash_init();
    if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        err = nvs_flash_init();
    }
    ESP_ERROR_CHECK(err);

    s_samples = xQueueCreate(16, sizeof(sample_t));
    s_state_lock = xSemaphoreCreateMutex();
    s_net_events = xEventGroupCreate();
    configASSERT(s_samples && s_state_lock && s_net_events);

    io_init();
    net_init();

    /* Estrutura de tarefas fixa do template: controle > sensores > publicação. */
    xTaskCreate(control_task, "control", 4096, NULL, 6, NULL);
    xTaskCreate(sensor_temperatura_task, "s_temperatura", 3072, NULL, 5, NULL);
    xTaskCreate(sensor_porta_task, "s_porta", 3072, NULL, 5, NULL);
    xTaskCreate(publish_task, "publish", 4096, NULL, 4, NULL);
}
