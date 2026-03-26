# Descripción del Proyecto

Este proyecto consiste en el diseño e implementación de un sistema de **sincronización de datos entre dos motores de bases de datos heterogéneos**, utilizando una arquitectura **Master–Slave**.

El sistema permite:

- Transferir datos desde un **MASTER (PostgreSQL)** hacia un **SLAVE (MariaDB)** → *Sync-IN*
- Enviar cambios realizados en el SLAVE hacia el MASTER → *Sync-OUT*
- Monitorear el proceso mediante una **interfaz web (Dashboard)**

La sincronización se realiza mediante **triggers, tablas de log y procesamiento en Python**.

---

# Arquitectura del Sistema
    MASTER (PostgreSQL - Pagila)
            ↑
         Sync-OUT
            ↑
    SLAVE (MariaDB - Pagila Slave)
            ↓
         Sync-IN
            ↓
    Dashboard Web (Flask)


---

# Tecnologías Utilizadas

## Herramientas de Desarrollo

- **Visual Studio Code**
  - Editor principal del proyecto
  - Desarrollo del backend en Python

---

## Bases de Datos

### PostgreSQL (MASTER)
- Administrado con **pgAdmin**
- Base de datos: **Pagila**
- Función:
  - Base de datos principal (maestra)
  - Fuente de datos del sistema

---

### MariaDB (SLAVE)
- Administrado con **DBeaver**
- Base de datos: `pagila_slave`
- Función:
  - Base de datos local
  - Captura cambios y operaciones transaccionales

---

# Base de Datos Utilizada

Se utilizó la base de datos **Pagila**, un modelo que simula un sistema de alquiler de películas.

Incluye tablas como:

- actor
- film
- category
- customer
- rental
- payment

---

## Clasificación de Tablas

### Tablas IN (MASTER → SLAVE)

- actor  
- category  
- language  
- film  
- film_actor  
- film_category  
- country  
- city  
- address  
- store  
- staff  
- inventory  

 Solo se sincronizan desde el MASTER

---

### Tablas OUT (SLAVE → MASTER)

- customer  
- rental  
- payment  

 Generan cambios locales que deben enviarse al MASTER

---

# Funcionamiento del Sistema

## Sync-IN (MASTER → SLAVE)

- Obtiene datos desde PostgreSQL
- Inserta o actualiza registros en MariaDB
- Evita duplicados mediante claves primarias

 Mantiene actualizado el SLAVE

---

## Sync-OUT (SLAVE → MASTER)

- Lee datos desde tablas `_log`
- Detecta operaciones:
  - INSERT
  - UPDATE
  - DELETE
- Envía los cambios al MASTER
- Marca registros como sincronizados
- Limpia automáticamente los logs

Sincroniza cambios transaccionales

---

# Captura de Cambios (Triggers)

Se implementaron triggers en las tablas OUT:

- AFTER INSERT  
- AFTER UPDATE  
- AFTER DELETE  

Estos almacenan los cambios en:

- `customer_log`
- `rental_log`
- `payment_log`

---

## Estructura de los Logs

Cada registro contiene:

- Tipo de operación
- Fecha y hora
- Datos en formato JSON
- Estado de sincronización (`synced`)

---

# Dashboard Web

Se desarrolló una interfaz web utilizando:

- **Flask (Python)**
- HTML + CSS + JavaScript
- En esta parte del dashboard se hizo con ayuda de AI

---

## Funcionalidades

- Ejecutar Sync-IN  
- Ejecutar Sync-OUT  
- Visualizar estado de sincronización  
- Mostrar logs del sistema  
- Ver salida del proceso en tiempo real  

---

# Características Clave

- Sincronización entre motores distintos  
- Uso de triggers para captura de cambios  
- Uso de JSON para flexibilidad  
- Configuración dinámica (`mapping.json`)  
- Dashboard interactivo  
- Limpieza automática de logs  
- Manejo de errores

---

## Autor

**Nombre:** Jonny Alejandro Gómez Cartagena  
**Carrera:** Ingeniería en Sistemas Computacionales  
**Institución:** UNITEC SPS, Honduras  
**Materia:** Teoría a la base de datos II / Proyecto Integrador  
**Año:** 2026
